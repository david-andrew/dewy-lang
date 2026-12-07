tcp_close_write | Closes the outgoing (write) half of the connection, sending FIN so the peer sees end-of-stream, while leaving the read half open. | yes | 4
tcp_end_send | Signals that the program has finished sending, closing the outgoing direction so the peer sees end-of-stream while the incoming direction stays open. | yes | 4
tcp_close_send | Closes the sending side of the connection (sends FIN); no more tcp_send calls are allowed, but incoming data can still be read. | yes | 4
tcp_half_close | Closes one direction of the connection, most likely the sending direction, leaving the other direction (receiving) open. | yes | 3
tcp_shutdown | Shuts down the whole connection in both directions (stops sending and receiving), possibly without releasing the handle until tcp_close. | no | 2
tcp_done_sending | Tells the peer that this side has no more data to send (sends FIN / end-of-stream), while the program can keep reading the peer's reply. | yes | 5
