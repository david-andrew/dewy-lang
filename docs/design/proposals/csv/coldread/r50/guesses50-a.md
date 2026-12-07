csv.write(sales) | Serializes the sales records to CSV and returns the CSV text as a string, eager | n/a | 2
csv.encode(sales) | Encodes the sales records into CSV text and returns it as a string, eager | n/a | 4
csv.dicts(x) | Parses CSV rows into an eager array of dictionaries keyed by column name | either | 2
csv.format(sales) | Formats the sales records as CSV text and returns a string, eager | n/a | 3
csv.parse<Sale>(x) | Parses CSV text into an eager array of Sale records | CSV text | 4
csv.dict_rows(x) | Yields each CSV row as a dictionary, returned as an eager array of dictionaries | either | 2
csv.each<Sale>(x) | Iterates the CSV rows as Sale records lazily, returned as a generator of Sale | either | 2
csv.stream<Sale>(x) | Reads CSV rows lazily from the file as Sale records, returned as a generator of Sale | file Path | 3
csv.rows(x) | Splits CSV into an eager array of rows, each row an array of strings | either | 2
csv.stream_dicts(x) | Reads CSV rows lazily from the file as dictionaries, returned as a generator of dictionaries | file Path | 3
to_csv(sales) | Converts the sales records to CSV text and returns it as a string | n/a | 4
csv.write(p"out.csv" sales) | Writes the sales records as CSV to the file at the path, returning nothing or an error value on failure | n/a | 4
csv.iter<Sale>(x) | Iterates the CSV input lazily as Sale records, returned as a generator of Sale | either | 3
csv.records<Sale>(x) | Reads the CSV input into an eager array of Sale records | either | 2
csv.read<Sale>(x) | Reads the CSV file eagerly into an array of Sale records, returning an error value on failure | file Path | 3
from_csv<Sale>(x) | Parses CSV text into an eager array of Sale records, returning an error value on failure | CSV text | 4
csv.to_text(sales) | Converts the sales records to CSV text and returns it as a string | n/a | 4
csv.stream_rows(x) | Reads CSV rows lazily from the file, returned as a generator of rows, each an array of strings | file Path | 3
