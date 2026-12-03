import {spawn} from 'node:child_process';
import {resolve} from 'node:path';
const children=[spawn(resolve('.venv/Scripts/python.exe'),['-m','uvicorn','backend.app.main:app','--host','127.0.0.1','--port','8000'],{stdio:'inherit'}),spawn(process.execPath,[resolve('frontend/node_modules/vite/bin/vite.js'),'--host','127.0.0.1'],{cwd:resolve('frontend'),stdio:'inherit'})];
let stopping=false;function stop(){if(stopping)return;stopping=true;for(const child of children)child.kill();}
for(const child of children){child.on('error',e=>{console.error(e);stop();});child.on('exit',stop);}process.on('SIGINT',stop);process.on('SIGTERM',stop);
