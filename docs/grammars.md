# Writing a grammar

A grammar is a text file with two parts: tokens, which say how to cut a file into words, and rules, which say how the words fit together. Try one in the [browser](https://onenoted.github.io/blood-shuttle/) first, then keep it in a `.shuttle` file. The commands on these pages expect `shuttle` on your `PATH` and run in this repository.

```text
%skip Space /\s+/;
%token Number /\d+/;
%left "+";

sum: sum "+" sum @add
   | "(" sum ")" @group
   | Number @number;
```

```sh
shuttle check examples/operators.shuttle
shuttle parse examples/operators.shuttle -t "2 ** -3"
```

Every declaration ends in a semicolon. `#` starts a comment.

## Tokens

- `%token Name "text";` or `%token Name /pattern/;` declares a token. `%skip` declares one that the rules never see, such as white space and comments.
- The longest match wins. Of two matches with the same length, the one declared first wins, so put keywords before the general name token. `check` warns about tokens that can never win.
- Texts in rules, such as `"+"`, are tokens too. They win over patterns, and don't need a declaration.
- A token has to read at least one character.

Patterns know `|`, `( )`, `*`, `+`, `?`, counts such as `{2}`, `{1,3}` and `{2,}`, classes such as `[a-z_]` and `[^"]`, and `.` for any character except a line feed. `\d`, `\s` and `\w` mean their ASCII sets, and `\D`, `\S`, `\W` everything else. `\x41` and `\u{1f342}` name a character by number. Spaces in a pattern count. There is no look-around, no back-reference and no lazy repetition.

Name a piece of a pattern to use it again. A fragment is not a token:

```text
%fragment Pair /[0-9]{2}/;
%fragment Hour /[01][0-9]|2[0-3]/;
%token Time /{Hour}:[0-5][0-9]/;
%token Year /{Pair}{2}/;
```

`shuttle scanner GRAMMAR` lists the tokens with an example of each and the states of the scanner. `shuttle tokens GRAMMAR FILE --show trace` shows how it went through a file.

## Strings, templates and nested comments

A quote can begin a string in one place and end it in another. Modes keep such tokens apart:

```text
%token Left "{" %push Code;
%token Text /[^{]+/;
%mode Code;
%token Id /[a-z]+/;
%token Right "}" %pop;
page: (Text | Left Id Right)*;
```

The scanner begins in `INITIAL`. Tokens after `%mode Name;` belong to that mode. After a token with `%push Name` the scanner goes there, `%pop` brings it back, and `%switch Name` changes the mode without going deeper. A file has to end in `INITIAL`. In rules, use tokens of other modes by name, since quoted text belongs to `INITIAL`.

[postcard.shuttle](../examples/postcard/postcard.shuttle) is a template language with strings inside code inside strings, and with comments that nest:

```sh
shuttle parse examples/postcard/postcard.shuttle examples/postcard/greeting.card
```

## Rules

```text
service: "route" Code ("daily" | "weekdays" | "weekends") "{" departure+ "}" @route;
departure: Time Name ("connect" "[" %list1(Code, ",", trailing) "]")? ";" @stop;
```

- The first rule is where a file starts, unless `%start name;` says otherwise.
- `( | )` groups, `?` means optional, `*` any number, `+` at least one.
- `%list(item, ",")` reads items with a separator between them, `%list1` at least one. With `trailing` as a third word, a separator may follow the last item.
- `%empty` marks an alternative that reads nothing.
- `@name` labels an alternative. Labels become the cases of the [generated parser](parsers.md), and the names in trees, selectors and styles.

Trees show what you wrote and not the helper rules behind `*` and `%list`. `shuttle expand GRAMMAR` prints those.

## Operators

Say which operators bind tighter and leave the rules short. Later lines bind tighter:

```text
%nonassoc Less;
%left Plus Minus;
%left Star Divide;
%precedence Unary;
%right Power;
```

`%left` makes `1 - 2 - 3` mean `(1 - 2) - 3`, `%right` the opposite, and `%nonassoc` refuses `1 < 2 < 3`. An alternative has the level of its last token. Give it another with `%prec`, as in `Minus expr %prec Unary @neg`. [operators.shuttle](../examples/operators.shuttle) has the whole example.

If Shuttle still finds two ways to read something, it says so. [Conflicts](conflicts.md) are the next page.

## Working on a grammar file

```sh
shuttle format examples/operators.shuttle
shuttle rename examples/operators.shuttle token N Number
```

Both print the result and leave the file alone. `rename` knows tokens, rules, labels, fragments and modes apart, even if they share a name. Your editor can do both through the [language server](servers.md).

## Limits

A grammar can have 1 MiB of text, 511 tokens, 512 rule names, 2,048 alternatives of up to 256 symbols, 32 modes and 256 fragments. Its scanner and its table can have 4,096 states each.
