# Commands

| Command | Option | What it does |
| --- | --- | --- |
| `pantry add NAME QTY` | | Adds QTY of NAME, or raises its quantity. |
| `pantry list` | `--sort name` | Lists every item by name (the default). |
| `pantry list` | `--sort qty` | Lists every item, highest quantity first. |
| `pantry remove NAME` | | Removes NAME. |

Every command takes `--file PATH` before the command name; without it, pantry uses `$PANTRY_FILE`, then `pantry.json`.
