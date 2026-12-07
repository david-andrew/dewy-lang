csv.to_text(sales) | Serializes the sales records into a CSV string. | n/a | 5
to_csv(sales) | Converts the sales records into a CSV string. | n/a | 5
csv.each<Sale>(x) | Returns a lazy generator that yields one Sale per CSV data row. | either | 3
csv.dict_rows(x) | Returns an eager array of dictionaries that map column headers to cell values. | CSV text | 4
csv.encode(sales) | Encodes the sales records as a CSV string. | n/a | 5
csv.write(p"out.csv" sales) | Writes the sales records as CSV to out.csv and returns success or an error. | n/a | 5
csv.records<Sale>(x) | Returns an eager array of Sale records decoded from the CSV rows. | either | 4
from_csv<Sale>(x) | Converts CSV text into an eager array of Sale records. | CSV text | 4
csv.write(sales) | Serializes the sales records and returns the CSV as a string. | n/a | 2
csv.dicts(x) | Returns an eager array of dictionaries keyed by CSV column headers. | either | 3
csv.stream<Sale>(x) | Returns a lazy generator that reads and decodes one Sale at a time. | file Path | 4
csv.rows(x) | Returns an eager array of CSV rows represented as arrays of cell strings. | either | 4
csv.iter<Sale>(x) | Returns a lazy generator over the CSV data rows decoded as Sale records. | either | 4
csv.stream_rows(x) | Returns a lazy generator that yields each CSV row as an array of cell strings. | file Path | 4
csv.format(sales) | Formats the sales records as a CSV string. | n/a | 5
csv.read<Sale>(x) | Reads a CSV file and returns an eager array of Sale records. | file Path | 5
csv.parse<Sale>(x) | Parses CSV text into an eager array of Sale records. | CSV text | 5
csv.stream_dicts(x) | Returns a lazy generator that yields a dictionary keyed by column headers for each data row. | file Path | 4
