import { io } from "socket.io-client";
import { createDemoSocket } from "./demoFeed";

/**
 * Live backend when one is reachable, precomputed demo feed when not.
 *
 * `npm run dev` against a running backend connects in milliseconds and behaves
 * exactly as before. The static hosted build has no backend, so after a short
 * grace period it falls back to the offline feed instead of showing an empty
 * map. If the backend appears later, the real socket takes over.
 */

const BACKEND = import.meta.env.VITE_BACKEND_URL || "http://localhost:4000";
const FALLBACK_AFTER_MS = 2500;

// A deployed static build has no backend to reach, and an insecure
// ws://localhost attempt from an https page only fills the console with
// errors. Try the socket only where a backend could plausibly be running.
const LOCAL_HOSTS = ["localhost", "127.0.0.1", "[::1]"];
const canReachBackend =
  import.meta.env.VITE_BACKEND_URL != null ||
  LOCAL_HOSTS.includes(window.location.hostname);

const real = canReachBackend
  ? io(BACKEND, { transports: ["websocket"], reconnectionAttempts: 3, timeout: 2000 })
  : null;

const handlers = [];
let source = null;
let demo = null;

function attach(next) {
  source = next;
  handlers.forEach(([event, fn]) => next.on(event, fn));
}

real?.on("connect", () => {
  if (source === real) return;
  if (demo) {
    demo.stop();
    demo = null;
  }
  console.info("[socket] live backend connected");
  attach(real);
});

setTimeout(() => {
  if (source) return;
  console.info("[socket] no backend reachable — replaying precomputed routes");
  demo = createDemoSocket();
  attach(demo);
}, real ? FALLBACK_AFTER_MS : 0);

export const isDemoMode = () => source !== real;

export const socket = {
  on(event, fn) {
    handlers.push([event, fn]);
    if (source) source.on(event, fn);
    return this;
  },
  off(event, fn) {
    const i = handlers.findIndex(([e, f]) => e === event && f === fn);
    if (i >= 0) handlers.splice(i, 1);
    if (source) source.off(event, fn);
    return this;
  },
  emit(event, ...args) {
    if (source) source.emit(event, ...args);
    return this;
  },
};
