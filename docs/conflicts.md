# Conflicts and ambiguity

A parser from Shuttle decides with one token of lookahead. Where the rules allow two decisions, there is a conflict, and Shuttle writes no parser until you settle it.

## See the problem

```sh
shuttle conflicts examples/ambiguous.shuttle
```

```text
4 conflicts

shift/reduce conflict in state 5 on "+"
  viable prefix: expr "+" expr
  shift to 3
  reduce 1: expr : expr "+" expr @add
  reached by "x+x+"
```

Read it like this: after `x+x` comes another `+`. The parser can go on (shift) or finish the first sum (reduce). The last line is the shortest text that gets there. In the [browser](https://onenoted.github.io/blood-shuttle/), take the example with the dangling else and switch between its two trees.

## Settle it

1. **Operators:** give them levels with `%left`, `%right` and `%nonassoc`, see [operators](grammars.md#operators). `shuttle states GRAMMAR` shows which level decided what.
2. **Lost context:** the simplest tables forget what came before. Compare the three kinds:

   ```sh
   shuttle compare examples/split.shuttle
   ```

   ```text
            states   items  actions  conflicts
   SLR          13      24       18          2 (2 reduce/reduce)
   LALR         13      24       18          2 (2 reduce/reduce)
   LR(1)        14      26       22          0
   ```

   Choose with `%parser slr;`, `%parser lalr;` or `%parser lr1;` in the grammar. Without that line it is SLR.
3. **Real ambiguity:** if the text itself has two meanings, change the language, or keep all readings.

`shuttle sets GRAMMAR` prints what can begin and follow each rule, and `shuttle states GRAMMAR --json` the whole automaton.

## Keep all readings

Some languages are ambiguous, English for one. These commands ignore the table and look for every tree:

```sh
shuttle ambiguity examples/readings/attachment.shuttle examples/readings/platform.txt
shuttle readings examples/readings/attachment.shuttle examples/readings/platform.txt --limit 2
```

*I saw the guide with the telescope near the station* has five readings. `ambiguity` counts them and shows where they part, `readings` prints the trees, smallest first. To prefer some, give labels a cost, and the cheapest reading comes first:

```sh
shuttle readings examples/readings/attachment.shuttle examples/readings/platform.txt --costs examples/readings/attach-to-verb.json --limit 1
```

`shuttle emit --with forest` writes a parser that does this. [examples/readings](../examples/readings) is a program around one. It takes up to 4,096 tokens and is slower than a parser with a table.

## Test a grammar

```sh
shuttle coverage examples/ferry.shuttle examples/strait.ferry
shuttle samples examples/ferry.shuttle examples/strait.ferry
```

`coverage` counts which tokens, rules, states and actions your files use, and names the unused tokens. `samples` writes a shortest text for every rule they miss. With `--suite` it prints a small set that covers them all.

When you change token patterns, `diff-lexer` finds the shortest text that the old and the new grammar cut differently:

```sh
shuttle diff-lexer examples/operators.shuttle examples/arithmetic.shuttle
```

`mise run bison` compares 20 of Shuttle's automata with those of GNU Bison, state by state.
