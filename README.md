# Snail Meter 🐌

A tiny snail that sits on your desktop and tells you how much of your Codex / ChatGPT usage is left. Its shell goes from green to amber to red as you use it up.

![The three sizes: numbers, snail and card](images/snail-meter.png)

- **Drag** it wherever you want.
- **Click** it to go to the next size: just the numbers, the snail, or a card with both limits and when they reset. It opens in the size you left it.
- **Right-click** for the menu: live mode, refresh, close.

## What you need

- **Codex** (the app or the CLI), signed in with your ChatGPT account and used at least once on this computer. If you only use ChatGPT in the browser, this won't have anything to read.
- **Python 3.9 or newer**. On Windows, the installer from [python.org](https://www.python.org/downloads/) has everything. There is nothing else to install.

Tested on Windows 10 only. It may work on Mac or Linux, but nobody has checked.

## How to run it

**The easy way:** ask your Codex.

> Download https://github.com/amyriadstars/snail-meter, read the code and tell me what it does, then run it and put a shortcut on my desktop.

**By hand:**

1. Click the green **Code** button above, then **Download ZIP**, and unzip it.
2. Double-click `snail_meter.pyw`. The snail shows up at the top right of your main screen.

To have it start with Windows, press `Win + R`, type `shell:startup`, and put a shortcut to `snail_meter.pyw` in the folder that opens.

## Not a snail person?

Click until only the numbers are left, and the snail is gone. Or ask your Codex to change it: *"open snail_meter.pyw and turn the snail into a cat"*. The animal lives in one function, `draw_critter()`, and the colors are at the top of the file.

## Where the numbers come from

**By default**, from notes Codex itself leaves on your computer after each turn (in `~/.codex/sessions`). Nothing leaves your machine. The catch: it only knows about Codex turns made on this computer, so if you also chat on your phone, the number is behind until your next Codex turn. The card tells you how old it is.

**Live mode** is off until you turn it on from the right-click menu. It asks ChatGPT once a minute, so it also counts what you use elsewhere. Before you turn it on:

- It uses the login Codex keeps on your computer (`~/.codex/auth.json`). The token goes only to `chatgpt.com`. The widget never shows it, logs it or saves it.
- The address it asks is **not a documented API**. It can stop working at any time, and OpenAI may not like it. If it fails, the snail goes back to the local notes.

You shouldn't take a stranger's word on any of this. It's one short file: read it, or have your Codex read it to you.

## Not official

This is a homemade widget. It isn't made or endorsed by OpenAI.

MIT license.
