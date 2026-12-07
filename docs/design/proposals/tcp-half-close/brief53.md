You are helping test whether names in a programming language are self-explanatory. Answer from the names alone. Don't open any files except this brief and the names file, don't search the web or any repository, and don't consult anything else.

Context: Dewy is a compiled language aiming for Python-like ease and C-like speed. Its TCP library has functions `tcp_connect`, `tcp_listen`, `tcp_accept`, `tcp_send(conn data)`, `tcp_receive(conn)` and `tcp_close(conn)`. Each name below is another function, called as `NAME(conn)` on an open connection.

For each name in the names file named in your task, write one line to the output file named in your task:
`name | what it does to the connection, one sentence | can the program still receive data on conn afterwards? yes / no / unsure | confidence 1-5`

Guess even when unsure. Don't revise earlier guesses after seeing later names. Write only your output file; change nothing else. Your final message: the output path.
