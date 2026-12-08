# Cold read r58: text unit names

Brief given to each reader:

> You are helping test whether names in a programming language's standard library are self-explanatory. Answer from the names alone. Don't open any files except this brief and the names file, don't search the web or any repository, and don't consult anything else.
> 
> Context: Dewy is a compiled language aiming for Python-like ease and C-like speed. Its text type `string` is indexed, sliced and measured by user-perceived character (grapheme cluster): `"é"` (e plus a combining accent) has length 1, and so does a family emoji built from several code points. Zero-argument members are written without parentheses. A regex search `s.find(re)` returns a match `m` whose `m.start` and `m.end` count those characters.
> 
> Each entry is one of:
> - `m.NAME`: a member on a regex match `m`. Say what value it gives.
> - `s.NAME`: a member on a text `s`. Say what it gives for `s = "日本 é!"` (a Japanese word, a space, e with combining accent, and !), including the value.
> - `s.pad_end(10 OPTION)`: padding `s` with spaces to 10. Say what the option changes.
> 
> For each entry in the names file named in your task, write one line to the output file named in your task:
> `entry | meaning, one sentence (with the value where asked) | confidence 1-5`
> 
> Guess even when unsure. Don't revise earlier guesses after seeing later entries. Write only your output file; change nothing else. Your final message: the output path.

## Reader 1

```
m.byte_offset | the byte position in the UTF-8 text where the match starts (a byte count, not a character count) | 3
m.byte_start | the byte offset in the UTF-8 encoding where the match begins | 4
m.raw_start | the raw byte offset in the text where the match begins, not the grapheme index that m.start gives | 2
m.start_byte | the byte offset in the UTF-8 encoding where the match begins | 4
m.utf8_start | the start position of the match counted in UTF-8 bytes | 3
s.cell_width | the number of terminal cells s occupies on screen, which for "日本 é!" is 7 | 3
s.code_points | the list of Unicode code points in s, which for "日本 é!" is 6 | 4
s.codepoints | the list of Unicode code points in s, which for "日本 é!" is 6 | 4
s.column_width | the number of terminal columns s occupies, which for "日本 é!" is 7 | 3
s.console_width | the number of console columns s occupies when printed, which for "日本 é!" is 7 | 2
s.display_width | the number of columns s takes up when displayed, which for "日本 é!" is 7 | 4
s.pad_end(10 by='columns') | pads s with spaces to 10 terminal columns, counting display width (a CJK character is 2) instead of graphemes | 3
s.pad_end(10 by_width=true) | pads s with spaces until its display width reaches 10 columns instead of counting characters | 3
s.pad_end(10 columns=true) | pads s with spaces to 10 terminal columns (display width) rather than grapheme count | 3
s.pad_end(10 display=true) | pads s with spaces to a display width of 10 columns instead of 10 characters | 3
s.pad_end(10 unit='columns') | pads s to 10 columns, measuring the unit as terminal columns rather than grapheme clusters | 3
s.runes | the code points of s as a sequence, which for "日本 é!" is 6 runes | 3
s.scalars | the Unicode scalar values of s, which for "日本 é!" is 6 | 4
s.terminal_width | the number of terminal columns s occupies, which for "日本 é!" is 7 | 3
s.unicode_scalars | the sequence of Unicode scalar values (code points) in s, which for "日本 é!" gives 6 items: 日, 本, space, e, combining accent, ! | 4
s.utf32 | the UTF-32 encoding of s as 32-bit units, one per code point, so "日本 é!" gives 6 units | 3
s.visual_width | the on-screen width of s in columns, which for "日本 é!" is 7 (each CJK character is 2) | 3
```

## Reader 2

```
m.byte_offset | Gives the byte offset of the match start in the underlying data, not the character index. | 4
m.byte_start | Gives the match start as a byte offset into the UTF-8 data. | 5
m.raw_start | Gives the match start in raw underlying units (probably bytes) rather than grapheme characters. | 3
m.start_byte | Gives the byte offset in the underlying UTF-8 data where the match starts, rather than the character index. | 5
m.utf8_start | Gives the match start as a UTF-8 byte offset. | 5
s.cell_width | Gives how many terminal columns s occupies, counting wide CJK characters as 2, so 日本 is 4 + space 1 + é 1 + ! 1 = 7. | 4
s.code_points | Gives the sequence (or count) of Unicode code points in s, which for "日本 é!" is 6. | 4
s.codepoints | Gives the sequence (or count) of Unicode code points in s, which for "日本 é!" is 6 (日, 本, space, e, combining accent, !). | 4
s.column_width | Gives the number of terminal columns s occupies, 7 for "日本 é!". | 4
s.console_width | Gives the number of terminal columns s takes up when printed, 7 for "日本 é!". | 4
s.display_width | Gives the width of s when displayed in terminal columns, 7 for "日本 é!". | 4
s.pad_end(10 by='columns') | Makes the padding count display columns (wide characters count as 2) instead of characters when reaching width 10. | 4
s.pad_end(10 by_width=true) | Pads based on the display width of s (wide characters count double) rather than the character count. | 4
s.pad_end(10 columns=true) | Makes the padding measure width in terminal columns (wide characters count 2) instead of characters. | 4
s.pad_end(10 display=true) | Pads using the displayed width of the text (wide characters count as 2) instead of character count. | 4
s.pad_end(10 unit='columns') | Makes the width of 10 be measured in terminal columns rather than characters. | 4
s.runes | Gives the Unicode code points of s as in Go, so 6 for "日本 é!" (e and the combining accent counted separately). | 4
s.scalars | Gives the Unicode scalar values (code points) of s, 6 for "日本 é!". | 4
s.terminal_width | Gives the number of terminal columns s occupies, 7 for "日本 é!". | 5
s.unicode_scalars | Gives the Unicode scalar values (code points) of s, 6 for "日本 é!". | 5
s.utf32 | Gives s as a sequence of UTF-32 code units, i.e. code points, 6 for "日本 é!". | 4
s.visual_width | Gives how wide s looks when rendered, in columns, 7 for "日本 é!". | 4
```

## Reader 3

```
m.byte_offset | The position of the start of the match counted in bytes from the beginning of the text (UTF-8), rather than in characters. | 4
m.byte_start | The byte index (UTF-8) at which the match begins, the byte-counted counterpart of m.start. | 5
m.raw_start | The match's start position in the underlying raw storage, most likely a byte offset into the UTF-8 data rather than a character index. | 2
m.start_byte | The byte offset (in the text's UTF-8 encoding) where the match begins, as opposed to m.start which counts characters. | 5
m.utf8_start | The offset where the match begins measured in UTF-8 bytes (code units) from the start of the text. | 4
s.cell_width | The number of terminal cells the text occupies when printed in a monospace grid, counting wide CJK characters as 2 and combining marks as 0: 7 (日=2, 本=2, space=1, é=1, !=1). | 4
s.codepoints | The sequence of Unicode code points in the text, 6 of them: U+65E5, U+672C, U+0020, U+0065, U+0301, U+0021. | 5
s.code_points | The sequence of Unicode code points in the text, 6 of them: U+65E5, U+672C, U+0020, U+0065, U+0301, U+0021 (the accent is separate from the e). | 5
s.column_width | The number of display columns the text occupies in a monospace layout: 7. | 3
s.console_width | The number of columns the text takes up when printed in a console/terminal: 7 (the two kanji are double width); less likely, it could be read as the width of the console itself. | 3
s.display_width | The number of monospace columns the text occupies when displayed: 7 (日 and 本 are 2 each, space, é and ! are 1 each). | 5
s.pad_end(10 by='columns') | Pads until the text occupies 10 terminal columns of display width rather than 10 characters, so here it adds 3 spaces (7 columns wide) instead of 5. | 4
s.pad_end(10 by_width=true) | Pads to a displayed width of 10 columns instead of a length of 10 characters, so wide characters count as 2 and 3 spaces are added rather than 5. | 4
s.pad_end(10 columns=true) | Counts the 10 as display columns rather than characters, so wide characters count double and only 3 spaces are added. | 3
s.pad_end(10 display=true) | Probably pads to 10 columns of display width rather than 10 characters (3 spaces added instead of 5); though it could be misread as also printing the result. | 2
s.pad_end(10 unit='columns') | Measures the target of 10 in terminal display columns instead of characters, so the padded result is 10 columns wide (3 spaces added, not 5). | 4
s.runes | The sequence of Unicode code points (as in Go's runes), 6 of them: 日, 本, space, e, combining acute accent, !. | 4
s.scalars | The sequence of Unicode scalar values (code points) in the text, 6 of them, with e and its combining accent separate; could be misread as something numeric by readers unfamiliar with the Unicode term. | 3
s.terminal_width | The number of terminal columns the text takes when printed: 7; though it could be misread as the width of the terminal window. | 3
s.unicode_scalars | The sequence of Unicode scalar values (code points excluding surrogates) in the text, 6 of them: 日, 本, space, e, U+0301, !. | 5
s.utf32 | The text encoded as UTF-32, i.e. an array of 6 32-bit code units, one per code point: 0x65E5, 0x672C, 0x20, 0x65, 0x301, 0x21. | 4
s.visual_width | The width the text appears to take on screen in monospace columns: 7 (wide kanji count 2 each). | 3
```

