# Fill in templates

[examples/postcard](../examples/postcard) is a template language with strings, code and comments inside each other. It is the example for [scanner modes](grammars.md#strings-templates-and-nested-comments).

```sh
blood run postcard.main -- examples/postcard/greeting.card traveler.name=Sam desk=B departure=08:30 port=Skagen route=North
```

```text
Welcome, Sam!
Your ferry leaves SKAGEN at 08:30.
Cabin see desk B • North
```

- `{{port}}` is replaced by the value you give as `port=...`. Names may contain dots. The last value wins.
- `{{port | upper}}` changes the value. The filters are `trim`, `upper`, `lower` and `json`.
- `{{cabin ?? "see desk {{desk}}"}}` uses the text after `??` if there is no `cabin`. That text can contain code again. A name that is missing in it only matters if the text is used.
- `{# ... #}` is a comment, and comments nest.
