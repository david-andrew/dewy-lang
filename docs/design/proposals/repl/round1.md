# REPL comfort, round 1: multi-line editing and highlighting

David (2026-12-06) asked for (a) rich multi-line editing like recent Python REPLs: move to any
earlier line of an unfinished input and edit it, with a way to force a new line when the input
looks complete (Ctrl+Enter if terminals can deliver it, a trailing `\` as the fallback), and
(b) syntax highlighting of what is typed. Key bindings are UX, not syntax.

## What others do

| | Buffer | History | Complete? | Force a new line | Paste | Highlighting |
|---|---|---|---|---|---|---|
| Python 3.13 (`_pyrepl`) | whole input, every line editable | whole entries; the file stores an entry's inner newlines as `\r\n` | `codeop` compile; Enter on an earlier line always inserts a line; blank line ends a block | none beyond the grammar (F3 paste mode) | bracketed paste: inserted as is, not run, no auto-indent | 3.14: keywords, strings, numbers, comments, from the tokenizer |
| prompt_toolkit / ptpython / IPython | whole buffer | whole entries | IPython asks the compiler; Enter at the end runs a complete input | Alt+Enter / Esc Enter; Ctrl+Enter needs CSI u | bracketed paste | Pygments lexer, by token class |
| fish | whole command line | whole entries | its parser | Alt+Enter; fish 4 turns on the kitty protocol and adds Shift+Enter, Ctrl+Enter | bracketed paste | its own parser's roles; indentation is drawn, not inserted |
| Julia | whole input | whole entries | `Meta.parse` incomplete | Alt+Enter | bracketed paste | none built in (OhMyREPL) |

Common ground: the buffer is the whole input; Up/Down move between its lines and reach
history only from the first or last line; history keeps whole entries; Enter runs a complete
input when the cursor is on its last line; bracketed paste inserts text verbatim; Alt+Enter
(Esc then Enter) is the universal "new line" key; highlighting follows the language's own
token classes.

### Ctrl+Enter in terminals

A legacy terminal sends Enter and Ctrl+Enter as the same `\r`, so a program must ask for more:

- **kitty keyboard protocol** (`CSI > 1 u` pushes "disambiguate", `CSI < u` pops it): Ctrl+Enter
  is `CSI 13;5u`, Shift+Enter `CSI 13;2u`, Alt+Enter `CSI 13;3u`. Ctrl+letters then also arrive
  as `CSI <letter>;5u` (and Esc as `CSI 27u`), so the decoder maps them back. kitty, foot,
  WezTerm, Ghostty, Alacritty (0.13+), iTerm2 (3.5+), VS Code's terminal (1.109+), Warp.
- **xterm modifyOtherKeys** (`CSI > 4;1 m`, reset with `CSI > 4 m`): Ctrl+Enter is
  `CSI 27;5;13~` (`CSI 13;5u` with formatOtherKeys). xterm, tmux (`extended-keys`), WezTerm,
  iTerm2.
- **Neither**: VTE terminals (GNOME Terminal, Ptyxis, Tilix), Konsole, the Linux console,
  older Windows consoles. There Alt+Enter, or Esc then Enter, is the key; a trailing `\`
  works everywhere.

A terminal that knows neither request ignores both (they are private-marker sequences). The
protocols must be off while an input runs: with the kitty protocol on, Ctrl+C would arrive as
`CSI 99;5u` instead of SIGINT. The prompt already switches the terminal to raw mode only while
it reads, so the requests go with that switch.

## Design

**Buffer.** The prompt edits the whole input as one text with a cursor. Lines show `>>> ` then
`... `. Wide lines wrap at the terminal's width (TIOCGWINSZ; no wrapping assumed when unknown).
Each key redraws the input from its first row.

**Enter** runs the input when it is complete and the cursor is on its last line. Otherwise it
inserts a line break. Complete means: brackets, quotes and block comments closed (the existing
`repl_open`), and the last line does not end in `\` (which Dewy reads as "this line goes on":
the backslash stays, with the meaning it has in a file). An empty input does nothing.

**New line** regardless of completeness: Ctrl+Enter, Shift+Enter and Alt+Enter in every
encoding above (`CSI 13;5u`, `CSI 13;2u`, `CSI 13;3u`, `CSI 27;5;13~`, `CSI 27;2;13~`,
`CSI 27;3;13~`, Esc CR, Esc LF), and a trailing `\`.

**Indentation.** A new line keeps the indentation of the line it breaks, plus four spaces after
an opening bracket; typing a closing bracket on a line of only spaces takes four back. Both are
skipped when more input is already waiting (typed ahead, or pasted by a terminal without
bracketed paste), so pasted text keeps its own indentation. Tab at the start of a line indents.

**Moving.** Left/Right cross line ends; Up/Down move between lines, keeping the column, and
recall history only from the first line (Up) or the last (Down): a recalled entry puts the
cursor at the end of its first line going back and of its last line going forward, so repeated
presses keep walking history. Ctrl+P/Ctrl+N are Up/Down. Home/End, Ctrl+A/Ctrl+E go to the
line's start and end. Ctrl+Left/Right and Alt+B/Alt+F move by words.

**Editing.** Backspace at a line's start joins it to the line above; Delete and Ctrl+D at a
line's end join the next one (Ctrl+D on an empty input quits). Ctrl+K deletes to the line's end
(at the end: the line break), Ctrl+U to its start, Ctrl+W and Alt+Backspace the word before the
cursor, Alt+D the word after. Ctrl+C drops the input; Ctrl+L clears the screen.

**History** keeps whole entries. `~/.dewy_history` stores an entry's inner line breaks as
`\r\n` and its end as `\n` (Python's choice), so older one-line files still load.

**Paste.** Bracketed paste (`CSI ? 2004 h`) is on while the prompt reads. Pasted text is
inserted as typed text never is: line breaks (CR, LF, CRLF) become line breaks, tabs stay, no
completion, no indentation, trailing line breaks dropped, and nothing runs until Enter.

**Highlighting** uses the compiler's own lexer (`dx_lex_no_intern`, the token kinds and symbols
in `dewy_tokens.dewy`), through a new entry point in `compiler/repl_highlight.dewy` that keeps
the lexer unchanged: lexer errors jump back to it, and an unfinished string or block comment is
coloured to the end of the input. Classes and their colours follow the VS Code grammar's scopes
under the Dark+ theme, in the 16 standard colours so terminal themes (light or dark) apply:

| Class (lexer) | VS Code scope | Colour |
|---|---|---|
| control keywords (`if else loop match return break continue import from test defer parallel concurrent spawn lazy`) | keyword.control | magenta |
| declarations and word operators (`let const and or not xor nand nor xnor in as transmute of is? isnt? in?`), `true false none`, `$metatags` | keyword.declaration, keyword.other.word-operator, constant.language, keyword.other.directive | blue |
| strings (`quoted`, `rawquoted`) | string.quoted.* | yellow |
| numbers (`integer`, `source_real`, `based_string`) | constant.numeric.* | green |
| comments (text the lexer skips that is not space) | comment.* | bright black |
| text the lexer rejects | invalid.illegal | red |

Colour is on only when standard input and output are both terminals, `TERM` is not `dumb`, and
`NO_COLOR` is unset or empty. The keyboard and paste requests need the same two terminals.
Piped input reads lines as before: no escape sequences, no editing.

## Alternatives not taken

- *Ctrl+J as the new-line key*: Enter arrives as LF in scripted terminals and some setups;
  treating LF as Enter keeps every existing transcript working.
- *Querying the terminal for kitty support* (`CSI ? u` with a DA1 fence, as fish 4 does): needs
  a timed read at start-up; push/pop is ignored where unsupported, which is what Neovim does.
- *Visual-only indentation* (fish): neat, but the text the user sees would differ from the text
  that runs and is saved.
- *Truecolor Dark+ colours*: exact in a dark theme, unreadable in light ones.
- *Running a pasted block at once*: Python 3.13 shows it first; seeing what runs is safer.
