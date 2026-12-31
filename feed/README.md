# The public feed

A small server that takes each finished minute from a node and shows it to everyone straight away. [`server.py`](server.py) is one file with no dependencies.

> **There is no public feed yet.** The code has been tested with one real node on a private server. An address will be added here when it opens. Until then, the first node's records are [on GitHub](https://github.com/mikeumus/common-noise-data), about five minutes behind.

## Read it

| Address | Gives |
|---|---|
| `/v1/latest` | The newest minute from every node |
| `/v1/stream` | Each new minute as it arrives (server-sent events) |
| `/v1/nodes` | Every node: its generator, first and last minute, and number of lines |
| `/v1/nodes/ID/latest` | The newest minute from one node |
| `/v1/nodes/ID/days` | The days that hold data |
| `/v1/nodes/ID/YYYY-MM-DD.jsonl` | A whole day, byte for byte as the node wrote it |

There are no averages or scores, on purpose. Early looks would spoil a later test.

## Send to it

Sending is optional and has its own program, [`publish.py`](../publish.py). `common_noise.py` still can't send anything.

```sh
python3 publish.py URL --dry-run    # show the newest line; sends nothing
python3 publish.py URL --invite CODE    # the first time
python3 publish.py URL              # keep sending
```

**What you send is public for good.** That includes every minute your node was running, which can hint at when someone is home. It also includes the node's random id, the kind of generator, the counts, any raw bits you kept and the radio's readings. Your `--area` text isn't sent. The program shows this and asks you to agree before it sends anything.

The feed can't check where a count came from. A node's description of itself is only its word.

## Run your own

```sh
python3 feed/server.py --dir ~/common-noise-feed    # this computer only, port 8787
```

- **New nodes need an invite.** `python3 feed/server.py --dir DIR --invite` prints a code that works once. Add a node id to keep that id for its owner. To let anyone join, start the server with `--open`.
- **Block a node** with `--block ID`. It disappears from the feed at once and can't send. `--unblock ID` brings it back.
- It listens only on its own computer. Put a web server with HTTPS in front before opening it to others.
- [`common-noise-feed.service`](common-noise-feed.service) runs it on Linux with few permissions.
- It checks every line before keeping it, accepts no free text (radio settings and camera checks must match a fixed list), refuses practice data, and stops accepting when the disk runs low.
- It doesn't store anyone's internet address. The web server in front might, so check its settings.
