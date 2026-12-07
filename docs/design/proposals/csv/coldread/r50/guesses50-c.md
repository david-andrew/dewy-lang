csv.read<Sale>(x) | Reads all Sale records from x and returns an eager array. | a file Path | 4
csv.write(p"out.csv" sales) | Writes the sales records to the given path as a CSV file. | n/a | 5
csv.records<Sale>(x) | Loads the Sale records in x and returns an eager array. | either | 3
csv.each<Sale>(x) | Yields each Sale from x and returns a lazy generator. | either | 3
csv.parse<Sale>(x) | Parses CSV text into Sale records and returns an eager array. | CSV text | 5
from_csv<Sale>(x) | Converts x into Sale records and returns an eager array. | either | 3
csv.dicts(x) | Reads each CSV row as a dictionary and returns an eager array. | either | 3
csv.to_text(sales) | Renders the sales records as CSV and returns a string. | n/a | 5
csv.encode(sales) | Encodes the sales records as CSV and returns a string. | n/a | 3
csv.stream<Sale>(x) | Streams Sale records from x and returns a lazy generator. | a file Path | 3
csv.write(sales) | Writes the sales records as CSV to standard output. | n/a | 2
csv.iter<Sale>(x) | Iterates Sale records from x and returns a lazy generator. | either | 4
to_csv(sales) | Converts the sales records to CSV and returns a string. | n/a | 4
csv.rows(x) | Reads the CSV rows and returns an eager array. | either | 3
csv.stream_dicts(x) | Streams each row as a dictionary and returns a lazy generator. | either | 4
csv.stream_rows(x) | Streams each CSV row and returns a lazy generator. | either | 4
csv.format(sales) | Formats the sales records as CSV and returns a string. | n/a | 4
csv.dict_rows(x) | Reads each row as a dictionary and returns an eager array. | either | 3
