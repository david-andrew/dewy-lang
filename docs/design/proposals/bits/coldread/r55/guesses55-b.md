buf.write_be(i v) | writes v into buf at offset i in big-endian byte order, overwriting the bytes there, and returns nothing | confidence 4
buf.get_be(i 4) | reads 4 bytes at offset i in big-endian order and returns them as an integer without changing buf | confidence 4
buf.read_le<uint32>(i) | reads a uint32 at offset i in little-endian order and returns it without changing buf | confidence 4
buf.push_bytes(v) | appends the bytes of v to the end of buf, growing it, with no byte-order conversion, and returns nothing | confidence 3
buf.read<uint32>(i byte_order='big') | reads a uint32 at offset i using the given byte_order (big by default) and returns it without changing buf | confidence 4
buf.append_be(v) | appends v to the end of buf in big-endian order, growing buf, and returns nothing | confidence 4
buf.read<uint32>(i) | reads a uint32 at offset i in the default byte order and returns it without changing buf | confidence 3
buf.push_le(v) | appends v to the end of buf in little-endian order, growing buf, and returns nothing | confidence 4
buf.get_le_signed(i 4) | reads 4 bytes at offset i in little-endian order as a signed integer and returns it without changing buf | confidence 4
buf.write_le(i v) | writes v into buf at offset i in little-endian order, overwriting the bytes there, and returns nothing | confidence 4
buf.put_le(i 4 v) | writes v as a 4-byte little-endian value at offset i, overwriting those bytes, and returns nothing | confidence 3
buf.read_be<uint32>(i) | reads a uint32 at offset i in big-endian order and returns it without changing buf | confidence 4
buf.append_le(v) | appends v to the end of buf in little-endian order, growing buf, and returns nothing | confidence 4
buf.read<uint32>(i endian='big') | reads a uint32 at offset i using the endian option (big by default) and returns it without changing buf | confidence 3
buf.push_be(v) | appends v to the end of buf in big-endian order, growing buf, and returns nothing | confidence 4
buf.write(i v byte_order='big') | writes v at offset i using the byte_order option (big by default), overwriting those bytes, and returns nothing | confidence 4
buf.get_le(i 4) | reads 4 bytes at offset i in little-endian order and returns them as an integer without changing buf | confidence 4
