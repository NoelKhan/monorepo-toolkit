import { test } from 'node:test';
import assert from 'node:assert/strict';
import { button } from '../src/index.js';

test('button', () => {
  assert.match(button('Pay'), /Pay/);
});
