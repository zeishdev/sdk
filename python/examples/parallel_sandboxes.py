"""Create several sandboxes and run a command in each."""

import asyncio
import os

import zeish


async def main() -> None:
    async with zeish.AsyncZeish() as z:
        sandboxes = await z.sandboxes.create_many(3, template=os.environ["ZEISH_TEMPLATE"])
        try:
            results = await asyncio.gather(
                *(sb.exec.run(f"echo worker {i}") for i, sb in enumerate(sandboxes))
            )
            for result in results:
                print(result.stdout, end="")
        finally:
            await asyncio.gather(*(sb.destroy() for sb in sandboxes))


if __name__ == "__main__":
    asyncio.run(main())
