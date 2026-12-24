/**
 * MT19937 matching CPython's `random.Random(seed).randbytes(n)`, so the TS runner
 * produces the same fixture bytes as the Python runner (scenarios use `random_bytes`).
 */
export class MersenneTwister {
  private mt = new Uint32Array(624);
  private index = 624;

  constructor(seed: number) {
    this.initByArray(seedKey(seed));
  }

  private initGenrand(s: number): void {
    this.mt[0] = s >>> 0;
    for (let i = 1; i < 624; i++) {
      const prev = this.mt[i - 1] ^ (this.mt[i - 1] >>> 30);
      this.mt[i] = (Math.imul(1812433253, prev) + i) >>> 0;
    }
    this.index = 624;
  }

  private initByArray(key: number[]): void {
    this.initGenrand(19650218);
    let i = 1;
    let j = 0;
    for (let k = Math.max(624, key.length); k > 0; k--) {
      const prev = this.mt[i - 1] ^ (this.mt[i - 1] >>> 30);
      this.mt[i] = ((this.mt[i] ^ Math.imul(prev, 1664525)) + key[j] + j) >>> 0;
      i++;
      j++;
      if (i >= 624) {
        this.mt[0] = this.mt[623];
        i = 1;
      }
      if (j >= key.length) j = 0;
    }
    for (let k = 623; k > 0; k--) {
      const prev = this.mt[i - 1] ^ (this.mt[i - 1] >>> 30);
      this.mt[i] = ((this.mt[i] ^ Math.imul(prev, 1566083941)) - i) >>> 0;
      i++;
      if (i >= 624) {
        this.mt[0] = this.mt[623];
        i = 1;
      }
    }
    this.mt[0] = 0x80000000;
  }

  private next(): number {
    if (this.index >= 624) {
      for (let k = 0; k < 624; k++) {
        const y = (this.mt[k] & 0x80000000) | (this.mt[(k + 1) % 624] & 0x7fffffff);
        this.mt[k] = this.mt[(k + 397) % 624] ^ (y >>> 1) ^ (y & 1 ? 0x9908b0df : 0);
      }
      this.index = 0;
    }
    let y = this.mt[this.index++];
    y ^= y >>> 11;
    y ^= (y << 7) & 0x9d2c5680;
    y ^= (y << 15) & 0xefc60000;
    y ^= y >>> 18;
    return y >>> 0;
  }

  /** `Random.randbytes(n)`: `getrandbits(8n).to_bytes(n, "little")`. */
  randbytes(n: number): Buffer {
    const out = Buffer.alloc(n);
    let bits = n * 8;
    for (let offset = 0; bits > 0; offset += 4, bits -= 32) {
      let word = this.next();
      if (bits < 32) word >>>= 32 - bits;
      for (let b = 0; b < 4 && offset + b < n; b++) out[offset + b] = (word >>> (8 * b)) & 0xff;
    }
    return out;
  }
}

function seedKey(seed: number): number[] {
  let n = BigInt(Math.abs(seed));
  const key: number[] = [];
  do {
    key.push(Number(n & 0xffffffffn));
    n >>= 32n;
  } while (n > 0n);
  return key;
}
