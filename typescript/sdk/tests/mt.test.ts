import { expect, test } from 'vitest';
import { MersenneTwister } from './mt.js';

// Vectors from CPython: random.Random(seed).randbytes(n).hex()
test('matches CPython randbytes', () => {
  expect(new MersenneTwister(7).randbytes(12).toString('hex')).toBe('38b4e652e44da7f2370d9e26');
  expect(new MersenneTwister(0).randbytes(5).toString('hex')).toBe('cd072cd862');
});
