tcp_close_send | Closes the sending side of the connection while leaving the receiving side open. | yes | 4
tcp_shutdown | Shuts down the connection, probably stopping communication in one or both directions without fully freeing it. | unsure | 2
tcp_half_close | Closes one direction (most likely sending) of the connection, keeping the other half open. | yes | 4
tcp_end_send | Ends the sending direction of the connection, signalling no more data will be sent. | yes | 4
tcp_close_write | Closes the write side of the connection so no more data can be sent. | yes | 4
tcp_done_sending | Signals to the peer that this side has finished sending data. | yes | 4
