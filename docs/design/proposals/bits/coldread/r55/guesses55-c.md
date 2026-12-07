buf.push_le(v) | Appends four little-endian bytes for v to buf and returns nothing. | 5
buf.read<uint32>(i endian='big') | Reads four big-endian bytes at i and returns a uint32 without modifying buf. | 5
buf.append_be(v) | Appends four big-endian bytes for v to buf and returns nothing. | 5
buf.read<uint32>(i) | Reads four native-endian bytes at i and returns a uint32 without modifying buf. | 2
buf.put_le(i 4 v) | Overwrites four bytes at i with the little-endian encoding of v and returns nothing. | 5
buf.write(i v byte_order='big') | Overwrites four bytes at i with the big-endian encoding of v and returns nothing. | 5
buf.read_be<uint32>(i) | Reads four big-endian bytes at i and returns a uint32 without modifying buf. | 5
buf.get_le(i 4) | Reads four little-endian bytes at i and returns an unsigned 32-bit integer without modifying buf. | 4
buf.write_be(i v) | Overwrites four bytes at i with the big-endian encoding of v and returns nothing. | 5
buf.push_bytes(v) | Appends four native-endian bytes for v to buf and returns nothing. | 2
buf.read_le<uint32>(i) | Reads four little-endian bytes at i and returns a uint32 without modifying buf. | 5
buf.get_le_signed(i 4) | Reads four little-endian bytes at i and returns a signed 32-bit integer without modifying buf. | 4
buf.push_be(v) | Appends four big-endian bytes for v to buf and returns nothing. | 5
buf.read<uint32>(i byte_order='big') | Reads four big-endian bytes at i and returns a uint32 without modifying buf. | 5
buf.write_le(i v) | Overwrites four bytes at i with the little-endian encoding of v and returns nothing. | 5
buf.get_be(i 4) | Reads four big-endian bytes at i and returns an unsigned 32-bit integer without modifying buf. | 4
buf.append_le(v) | Appends four little-endian bytes for v to buf and returns nothing. | 5
