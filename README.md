# Roblox Name Check

See who already uses a game name before you publish your Roblox game.

It ignores emoji, `[UPDATE]` tags, capitals and punctuation, so `[🎄] Cool Game!` counts as `cool game`.
It also finds names that are easy to mix up with yours.

## Use

You need Python 3.10 or newer. There is nothing else to install.

```bash
./roblox_name_check.py                  # opens the page in your browser
./roblox_name_check.py "Grow a Garden"  # answers in the terminal
```

Add `--mine UNIVERSE_ID` to leave your own game out, or `--json` for scripts.

## Good to know

- **A clear result doesn't mean the name is free.** Roblox hides many new games and games for older players from
  searches that aren't signed in. The app gives you a link to finish the check in your own signed-in browser.
- It does not check trademarks.
- It uses Roblox's public web search, which is not an official developer API and may change.
- Not made by or connected to Roblox. It never asks for your account.

## License

MIT. See [LICENSE](LICENSE).
