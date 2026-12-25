# Desktop

`sandbox.desktop` lets an agent see and use the screen: screenshots, mouse, keyboard,
clipboard and a browser. It works on Windows and on Linux templates that have a desktop.

`act` runs its actions in order and returns a new screenshot, so an agent can look, act and
look again in one call. Coordinates are pixels of that screenshot.

## Python

```python
from pathlib import Path

import zeish
from zeish import Click, PressKey, TypeText

with zeish.Zeish() as z:
    with z.sandboxes.create(template="<template id>") as sandbox:
        desktop = sandbox.desktop
        desktop.prepare_browser()
        desktop.navigate("https://example.com")

        result = desktop.act([Click(480, 540), PressKey("ctrl+l"), TypeText("zei.sh")])
        if not result.ok:
            raise RuntimeError(result.error)
        Path("screen.png").write_bytes(result.screenshot.data)
        print(result.screenshot.width, result.screenshot.height)
```

## TypeScript

```ts
import { writeFile } from 'node:fs/promises';
import { Zeish } from '@zeish/sdk';

await using zeish = new Zeish();
await using sandbox = await zeish.sandboxes.create({ template: '<template id>' });
const { desktop } = sandbox;
await desktop.prepareBrowser();
await desktop.navigate('https://example.com');

const result = await desktop.act([
  { type: 'click', x: 480, y: 540 },
  { type: 'key', key: 'ctrl+l' },
  { type: 'text', text: 'zei.sh' },
]);
if (result.error) throw new Error(result.error);
await writeFile('screen.png', result.screenshot!.data);
```

## Command line

```bash
zeishctl sandboxes desktop browser prepare SANDBOX_ID
zeishctl sandboxes desktop browser navigate SANDBOX_ID https://example.com
zeishctl sandboxes desktop act SANDBOX_ID --action click:480,540 --action key:ctrl+l \
  --action type:zei.sh --screenshot screen.png
```

## Windows

- The screen is 1920x1080. A new browser window covers its left half.
- There is one display, `d1`. Opening another one fails.
- While a person controls the screen in the dashboard, input from an agent fails and
  screenshots still work.

## Next

[Configuration and errors](configuration.md)
