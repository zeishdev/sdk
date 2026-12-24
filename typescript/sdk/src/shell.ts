/** POSIX shell quoting, same output as Python's `shlex.quote` / `shlex.join`. */
const SAFE = /^[A-Za-z0-9@%+=:,./-]+$/;

export function shellQuote(value: string): string {
  if (value === '') return "''";
  if (SAFE.test(value)) return value;
  return `'${value.replace(/'/g, `'"'"'`)}'`;
}

export function shellJoin(argv: readonly string[]): string {
  return argv.map(shellQuote).join(' ');
}
