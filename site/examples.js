const arithmetic = String.raw`%skip Space /\s+/;
%token Number /\d+(\.\d+)?/;

%left "+" "-";
%left "*" "/";

expr: expr "+" expr @add
    | expr "-" expr @subtract
    | expr "*" expr @multiply
    | expr "/" expr @divide
    | "(" expr ")" @group
    | Number @number;
`

const json = String.raw`%skip Space /\s+/;
%token String /"([^"\\]|\\.)*"/;
%token Number /-?\d+(\.\d+)?/;

value: "{" %list(pair, ",") "}" @object
     | "[" %list(value, ",") "]" @array
     | String @string
     | Number @number
     | "true" @true
     | "false" @false
     | "null" @null;

pair: String ":" value @pair;
`

const knitting = String.raw`%skip Space /[ ,]+/;
%token Count /\d+/;

row: step+ @row;

step: "k" Count @knit
    | "p" Count @purl
    | "yo" @yarn
    | "k2tog" @join
    | "[" step+ "]" "x" Count @repeat;
`

const plans = String.raw`%skip Space /\s+/;
%token Word /[a-z]+/;

plan: "if" Word "then" plan @if
    | "if" Word "then" plan
      "else" plan @if_else
    | Word @do;
`

export const examples = [
    {
        title: "Arithmetic", grammar: arithmetic, line: "8 + 4 * (7 - 2)",
        tries: [
            {title: "Let + bind tighter than *", grammar: arithmetic.replace(/(%left.*\n)(%left.*\n)/, "$2$1")},
            {title: "Delete the %left lines", grammar: arithmetic.replace(/(%left.*\n){2}\n/, "")},
            {title: "Forget the 2", line: "8 + 4 * (7 - )"}
        ]
    },
    {
        title: "JSON", grammar: json, line: '{"dock": 2, "eta": [null, 40]}',
        tries: [
            {title: "Add a trailing comma", line: '{"dock": 2, "eta": [null, 40],}'},
            {title: "Allow trailing commas", grammar: json.replaceAll('",")', '",", trailing)'), line: '{"dock": 2, "eta": [null, 40],}'}
        ]
    },
    {
        title: "Knitting", grammar: knitting, line: "k2 [yo k2tog] x3 p2",
        tries: [
            {title: "Repeat a repeat", line: "k1 [p1 [yo k2tog] x2] x4"},
            {title: "Lose a bracket", line: "k2 [yo k2tog x3 p2"}
        ]
    },
    {
        title: "Dangling else", grammar: plans, line: "if wet then if cold then tea else walk",
        tries: [{title: "Give else to the nearest if", grammar: plans.replace("\nplan:", '%precedence "then";\n%precedence "else";\n\nplan:')}]
    }
]
