# Calculate with units

[examples/worksheet](../examples/worksheet) is a small language that knows metres from seconds, built on a generated LALR parser. Each statement ends with a semicolon. Evaluate a file with `blood run worksheet.main -- path/to/input.sheet` or pass one expression with `blood run worksheet.main -- --expr "2 [mi] as [km]"`. Double-quote the argument in the shell. The worksheet itself has no string type.

```text
unit tray = 24 [oz];
let count = 18;
show mass = count * 1 [tray] as [kg];
show perBox = mass / 3 as [lb];
```

- **unit** registers a positive scale for this worksheet. It cannot replace a known unit or use an implicit prefix on a custom definition.
- **let** binds a variable to an expression. **show** both binds the name and emits a result. The optional **as** clause changes only the displayed value. Later references retain the original SI quantity.
- Variables and units have separate namespaces. Names are case-sensitive ASCII identifiers. Define each variable once, before use. The constants `pi` and `tau` are already bound. The words `unit`, `let`, `show` and `as` are reserved.
- Addition and subtraction require identical dimensions. Multiplication and division combine them. Use explicit operators, including inside the unit brackets. Powers take an integer from −32 to 32. The exponent binds before unary negation. Use parentheses for nested powers.
- `max`, `min`, `sum` and `mean` take one or more like quantities. `hypot` takes two. `abs` takes one. `sqrt` requires a nonnegative argument whose dimension exponents are all even.

## Unit catalog

The following symbols allow one decimal SI prefix, from q through Q. Use `u` for micro. The mass symbol accepts prefixes on grams, so `kg` is a kilogram. Use `K` for temperature differences. Affine scales such as Celsius and Fahrenheit are unsupported.

```text
m g s A K mol cd
Hz N Pa J W Wh V C Ah ohm F H L bar
```

Other fixed names are listed below. The day and week are fixed durations. Calendar arithmetic is outside the language.

```text
one pct ppm
min h day week
in ft yd mi nmi mph kn
lb oz galUS atm
```

For example, `1 [m/s^2]`, `1 [m*s^-2]` and `1 [N/kg]` represent the same acceleration. To express a quantity in base units, leave off the display clause.

## Output and limits

The default table rounds for display. Pass `--json` before the file name or `--expr` for numeric values, unit labels and half-open UTF-8 byte ranges for each show statement. One-line expressions are wrapped in `show result = ...;` before parsing. Ranges and diagnostics refer to that expanded source.

The runtime uses binary64 numbers. It checks finite results, dimensions and division by zero. It does not track uncertainty or guarantee decimal precision. A worksheet can have 4,096 variables and 256 units of its own. Dimension exponents must stay between −64 and 64.

## Build a standalone copy

```sh
blood build worksheet.main -o build/worksheet
build/worksheet examples/worksheet/crossing.sheet
```

[examples/worksheet](../examples/worksheet) is a complete package. Its parser `syntax.blood` was written by `shuttle emit`, so the folder can be copied and built without the grammar or the rest of Shuttle.
