import socket  # noqa: F401
import threading
import argparse
import os
import traceback
import gzip
import time

# MAX_THREADS = 5

valid_encoding_list = ["gzip"]

def parse_arguments():

    parser = argparse.ArgumentParser(description="Simple threaded HTTP server")
    parser.add_argument('--directory', type=str, help='Absolute path to the directory where file resides')
    args = parser.parse_args()

    return args

def fetch_data_from_post_req(request, sock, addr):

    try:
        print("Fetching data from post request")
        buffer = request

        while '\r\n\r\n' not in buffer:

            print("fetching data in chunks")
            chunk = sock.recv(4096)
            print("Fetched data successfully")
            if not chunk:
                print("chunk is empty, breaking the loop")
                break

            buffer += chunk

        print("Found \\r\\n\\r\\n in the data.")

        request_header, request_body = buffer.split("\r\n\r\n", 1)
        request_header_lines = request_header.split("\r\n")

        request_header_dict = {}

        for line in request_header_lines[1:]:
            print(line)
            key, value = line.split(":", 1)
            key = key.strip()
            value = value.strip()
            request_header_dict[key] = value

        content_len = request_header_dict["Content-Length"]
        print(f"content_len: {content_len}")

        body = request_body
        to_read = int(content_len) - len(request_body)

        while to_read > 0:
            chunk = sock.recv(4096)

            if not chunk:
                break

            body += chunk
            to_read -= len(chunk)

        return body

    except Exception as e:
        print(f"Error occurred: {str(e)}")


def get_request_header_dict(request):

    request_header = request.split("\r\n\r\n", 1)[0]
    request_header_lines = request_header.split("\r\n")

    request_header_dict = {}

    for line in request_header_lines[1:]:
        # print(line)
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        request_header_dict[key] = value

    return request_header_dict

def handle_client(args, sock, addr):
    while True:
        print("in while loop")
        try:
            print("receiving data from client")
            # time.sleep(5)
            request = sock.recv(4096).decode()
            if not request:
                print("Client closed the connection")
                break
            print(f"request: {request}")

            request_header_dict = get_request_header_dict(request)

            if request.startswith("GET / HTTP/1.1"):
                response = "HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n"

            elif request.startswith("GET /echo/"):
                req_typ, req_param, http_ver = request.split("\r\n")[0].split()
                # request_header_dict = get_request_header_dict(request)
                str_val = req_param.split("/")[-1]
                len_str_val = len(str_val)
                accept_encoding = request_header_dict.get("Accept-Encoding")
                print(f"accept_encoding: {accept_encoding}")

                selected_encoding = []

                if accept_encoding:
                    accept_encoding_list = accept_encoding.split(",")
                    for encoding in accept_encoding_list:
                        if encoding.strip() in valid_encoding_list:
                            selected_encoding.append(encoding.strip())

                print(f"selected_encoding: {selected_encoding}")

                if accept_encoding == None or len(selected_encoding) == 0:
                    response = f"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: {len_str_val}\r\n\r\n{str_val}"
                    if request_header_dict.get("Connection") == "close":
                        response = response.replace("\r\n\r\n", "\r\nConnection: close\r\n\r\n")
                        print(f"response after adding connection header: {response}")
                    sock.sendall(response.encode("utf-8"))
                else:
                    content_encoding = selected_encoding[0]
                    str_gzipped = gzip.compress(str_val.encode("utf-8")) if content_encoding == "gzip" else str_val
                    len_str_gzipped = len(str_gzipped)
                    response_header = f"HTTP/1.1 200 OK\r\nContent-Encoding: {content_encoding}\r\nContent-Type: text/plain\r\nContent-Length: {len_str_gzipped}\r\n\r\n"
                    if request_header_dict.get("Connection") == "close":
                        response_header = response_header.replace("\r\n\r\n", "\r\nConnection: close\r\n\r\n")
                        print(f"response after adding connection header: {response_header}")
                    sock.sendall(response_header.encode("utf-8"))
                    sock.sendall(str_gzipped)

                    # response = f"HTTP/1.1 200 OK\r\nContent-Encoding: {content_encoding}\r\nContent-Type: text/plain\r\nContent-Length: {len_str_gzipped}\r\n\r\n{str_gzipped}"
                    # sock.sendall(response.encode("utf-8"))
                    # response_body = str_gzipped
                    # response_bytes = response_header.encode('utf-8') + response_body
                    # response = f"HTTP/1.1 200 OK\r\nContent-Encoding: {content_encoding}\r\nContent-Type: text/plain\r\nContent-Length: {len_str_gzipped}\r\n\r\n{str_gzipped}"
                    # response = response_bytes.decode('utf-8')

                # return True

            elif request.startswith("GET /user-agent"):
                request_lines = request.split("\r\n")
                for line in request_lines:
                    if line.startswith("User-Agent"):
                        usr_agnt_val = line[12:]
                len_usr_agnt = len(usr_agnt_val)
                response = f"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: {len_usr_agnt}\r\n\r\n{usr_agnt_val}"

            elif request.startswith("GET /files/"):
                abs_dir = args.directory
                req_typ, req_param, http_ver = request.split("\r\n")[0].split()
                file_name = req_param.split("/")[-1]
                file_path = f"{abs_dir}/{file_name}"
                if os.path.isfile(file_path):
                    print("File exists")
                    with open(file_path, "r") as f:
                        data = f.read()

                    len_data = len(data)
                    response = f"HTTP/1.1 200 OK\r\nContent-Type: application/octet-stream\r\nContent-Length: {len_data}\r\n\r\n{data}"
                else:
                    print("File does not exists")
                    response = "HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\n\r\n"

            elif request.startswith("POST /files"):
                print("In post call:")
                print(f"request: {request}")
                data = fetch_data_from_post_req(request, sock, addr)
                abs_dir = args.directory
                req_typ, req_param, http_ver = request.split("\r\n")[0].split()
                file_name = req_param.split("/")[-1]
                file_path = f"{abs_dir}/{file_name}"

                with open(file_path, "wb") as w:
                    w.write(data.encode("utf-8"))

                response = "HTTP/1.1 201 Created\r\n\r\n"

            else:
                response = "HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\n\r\n"

            if request_header_dict.get("Connection") == "close":
                response = response.replace("\r\n\r\n", "\r\nConnection: close\r\n\r\n")
                print(f"response after adding connection header: {response}")

            if request.startswith("GET /echo/"):
                pass
            else:
                print("Sending response to client")
                sock.sendall(response.encode("utf-8"))
                print("sent response to client successfully")
            if request_header_dict.get("Connection") == "close":
                sock.close()
                break
        except ConnectionAbortedError:
            print("Connection was aborted by the client")
            break
        except Exception as e:
            print(f"Error occurred: {str(e)}")
            print(traceback.format_exc())
            break

def main():

    args = parse_arguments()

    # You can use print statements as follows for debugging, they'll be visible when running tests.
    print("Logs from your program will appear here!")

    # Uncomment this to pass the first stage
    #
    # server_socket = socket.create_server(("localhost", 4221), reuse_port=True)
    server_socket = socket.create_server(("localhost", 4221))
    # server_socket = socket.create_server(("0.0.0.0", 4221))
     # wait for client
    # print(sock)
    # print(addr)

    while True:
        sock, addr = server_socket.accept()
        thread = threading.Thread(target=handle_client, args=(args, sock, addr))
        thread.start()

if __name__ == "__main__":
    main()
