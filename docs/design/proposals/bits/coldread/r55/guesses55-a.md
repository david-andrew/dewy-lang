buf.read<uint32>(i) | Reads 4 bytes at offset i in native (probably little-endian) order and returns a uint32, without modifying or growing buf. | 4
buf.push_be(v) | Appends the 4 bytes of v in big-endian order to the end of buf (grows it), returning nothing. | 4
buf.get_le(i 4) | Reads 4 bytes starting at i as a little-endian unsigned integer and returns it (likely uint32 or uint64), without modifying buf. | 4
buf.write_le(i v) | Overwrites the 4 bytes at offset i with v in little-endian order, returning nothing and not appending. | 4
buf.append_le(v) | Appends v's 4 bytes in little-endian order to the end of buf (grows it), returning nothing. | 4
buf.read_be<uint32>(i) | Reads 4 bytes at i as big-endian and returns a uint32, without modifying buf. | 5
buf.put_le(i 4 v) | Overwrites 4 bytes at offset i with the low 4 bytes of v in little-endian order, returning nothing. | 4
buf.push_bytes(v) | Appends the 4 bytes of v in native (probably little-endian) order to the end of buf (grows it), returning nothing. | 2
buf.read<uint32>(i endian='big') | Reads 4 bytes at i as big-endian and returns a uint32, without modifying buf. | 5
buf.write(i v byte_order='big') | Overwrites the 4 bytes at offset i with v in big-endian order, returning nothing. | 4
buf.get_le_signed(i 4) | Reads 4 bytes at i as a little-endian two's-complement signed integer and returns it (int32 or int64), without modifying buf. | 4
buf.push_le(v) | Appends v's 4 bytes in little-endian order to the end of buf (grows it), returning nothing. | 4
buf.read_le<uint32>(i) | Reads 4 bytes at i as little-endian and returns a uint32, without modifying buf. | 5
buf.append_be(v) | Appends v's 4 bytes in big-endian order to the end of buf (grows it), returning nothing. | 4
buf.write_be(i v) | Overwrites the 4 bytes at offset i with v in big-endian order, returning nothing. | 4
buf.read<uint32>(i byte_order='big') | Reads 4 bytes at i as big-endian and returns a uint32, without modifying buf. | 5
buf.get_be(i 4) | Reads 4 bytes starting at i as a big-endian unsigned integer and returns it (likely uint32 or uint64), without modifying buf. | 4
