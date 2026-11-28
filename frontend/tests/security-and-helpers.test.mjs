import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { getErrorMessage, parseApiErrorDetail, resolveApiBase } from "../src/lib/apiHelpers.ts";
import { DEFAULT_COORDS, getCurrentCoords } from "../src/lib/location.ts";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, "..");

function collectSourceFiles(dir) {
  const entries = fs.readdirSync(dir, { withFileTypes: true });
  const files = [];
  for (const entry of entries) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      files.push(...collectSourceFiles(full));
    } else if (/\.(ts|tsx|js|mjs)$/.test(entry.name)) {
      files.push(full);
    }
  }
  return files;
}

test("resolveApiBase normalizes origins and defaults cleanly", () => {
  assert.equal(resolveApiBase(undefined), "http://localhost:8000/api/v1");
  assert.equal(resolveApiBase(""), "http://localhost:8000/api/v1");
  assert.equal(
    resolveApiBase("https://breathewise-ai-backend-t7ff.onrender.com/"),
    "https://breathewise-ai-backend-t7ff.onrender.com/api/v1"
  );
  assert.equal(
    resolveApiBase("https://api.example.com/api/v1///"),
    "https://api.example.com/api/v1"
  );
});

test("getErrorMessage extracts Error message safely and falls back", () => {
  assert.equal(getErrorMessage(new Error("Request timed out"), "Fallback"), "Request timed out");
  assert.equal(getErrorMessage(new Error(""), "Fallback"), "Fallback");
  assert.equal(getErrorMessage("raw string", "Fallback"), "Fallback");
  assert.equal(getErrorMessage(null, "Fallback"), "Fallback");
});

test("parseApiErrorDetail handles FastAPI string, validation array, and object errors", () => {
  assert.equal(parseApiErrorDetail({ detail: "Invalid email or password." }, 401), "Invalid email or password.");
  assert.equal(
    parseApiErrorDetail(
      { detail: [{ msg: "Value error, Password needs a number" }, { message: "Email invalid" }] },
      422
    ),
    "Password needs a number. Email invalid"
  );
  assert.equal(parseApiErrorDetail({ detail: { message: "Rate limit exceeded" } }, 429), "Rate limit exceeded");
  assert.equal(parseApiErrorDetail({}, 503), "HTTP 503");
});

test("getCurrentCoords falls back to DEFAULT_COORDS when geolocation is unavailable or denied", async () => {
  const originalNavigator = Object.getOwnPropertyDescriptor(globalThis, "navigator");
  try {
    Object.defineProperty(globalThis, "navigator", {
      value: undefined,
      configurable: true,
    });
    const unavailable = await getCurrentCoords();
    assert.deepEqual(unavailable, { ...DEFAULT_COORDS, isFallback: true });

    Object.defineProperty(globalThis, "navigator", {
      value: {
        geolocation: {
          getCurrentPosition(_ok, errCb) {
            errCb(new Error("denied"));
          },
        },
      },
      configurable: true,
    });
    const denied = await getCurrentCoords();
    assert.deepEqual(denied, { ...DEFAULT_COORDS, isFallback: true });

    Object.defineProperty(globalThis, "navigator", {
      value: {
        geolocation: {
          getCurrentPosition(okCb) {
            okCb({ coords: { latitude: 19.076, longitude: 72.8777 } });
          },
        },
      },
      configurable: true,
    });
    const live = await getCurrentCoords();
    assert.deepEqual(live, { lat: 19.076, lon: 72.8777, isFallback: false });
  } finally {
    if (originalNavigator) {
      Object.defineProperty(globalThis, "navigator", originalNavigator);
    } else {
      delete globalThis.navigator;
    }
  }
});

test("frontend source avoids dangerous XSS sinks and hardcoded secrets", () => {
  const srcFiles = collectSourceFiles(path.join(frontendRoot, "src"));
  assert.ok(srcFiles.length > 10);

  const dangerousPatterns = [
    /dangerouslySetInnerHTML/,
    /\beval\s*\(/,
    /\bnew\s+Function\s*\(/,
    /document\.write\s*\(/,
    /AIza[0-9A-Za-z_-]{20,}/,
    /sk-[0-9A-Za-z]{20,}/,
  ];

  for (const file of srcFiles) {
    const content = fs.readFileSync(file, "utf8");
    for (const pat of dangerousPatterns) {
      assert.equal(pat.test(content), false, `Forbidden pattern ${pat} found in ${file}`);
    }
  }
});

test("next.config.ts defines core HTTP security headers", () => {
  const configText = fs.readFileSync(path.join(frontendRoot, "next.config.ts"), "utf8");
  for (const header of [
    "X-Content-Type-Options",
    "X-Frame-Options",
    "Referrer-Policy",
    "Permissions-Policy",
  ]) {
    assert.ok(configText.includes(header), `Missing security header ${header} in next.config.ts`);
  }
});
