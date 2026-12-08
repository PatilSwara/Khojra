import { spawn } from 'node:child_process';
import { resolve } from 'node:path';

const frontend = resolve('frontend');
const python = resolve(
  '.venv',
  process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python',
);
const vite = resolve(frontend, 'node_modules/vite/bin/vite.js');
const children = [
  spawn(
    python,
    ['-m', 'uvicorn', 'backend.app.main:app', '--host', '127.0.0.1', '--port', '8000'],
    { stdio: 'inherit' },
  ),
  spawn(process.execPath, [vite, '--host', '127.0.0.1'], {
    cwd: frontend,
    stdio: 'inherit',
  }),
];

let stopping = false;
function stop(exitCode = 0) {
  if (stopping) return;
  stopping = true;
  if (exitCode) process.exitCode = exitCode;
  for (const child of children) child.kill();
}
for (const child of children) {
  child.on('error', (error) => {
    console.error(error);
    stop(1);
  });
  child.on('exit', (code) => stop(code || 0));
}
process.on('SIGINT', () => stop());
process.on('SIGTERM', () => stop());
