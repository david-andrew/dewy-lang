tcp_half_close | Closes the sending direction of the connection so no more data can be sent, while data can still be received on it. | yes | 4
tcp_end_send | Ends sending on the connection, so the peer sees no more data from this side, and the connection stays open for receiving. | yes | 3
tcp_done_sending | Signals that this side has finished sending data; the connection remains open so the program can still receive. | yes | 3
tcp_shutdown | Shuts the connection down, which could mean both directions or just sending, so the effect is unclear from the name. | unsure | 2
tcp_close_write | Closes the write side of the connection, so no more data can be written, while receiving still works. | yes | 4
tcp_close_send | Closes the send side of the connection, so no more data can be sent, while receiving still works. | yes | 4
