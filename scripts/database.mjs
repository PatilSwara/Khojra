import EmbeddedPostgres from 'embedded-postgres';
import { existsSync,mkdirSync,readFileSync,writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { randomBytes } from 'node:crypto';
const base=resolve('local_data');mkdirSync(base,{recursive:true});
const settingsPath=resolve(base,'database-settings.json');
const settings=existsSync(settingsPath)?JSON.parse(readFileSync(settingsPath,'utf8')):{password:randomBytes(24).toString('hex'),port:55432};
writeFileSync(settingsPath,JSON.stringify(settings));
const cluster=resolve(base,'postgres');
const pg=new EmbeddedPostgres({databaseDir:cluster,user:'khojra',password:settings.password,port:settings.port,persistent:true,postgresFlags:['-h','127.0.0.1'],onLog:()=>{},onError:message=>console.error(String(message))});
if(!existsSync(resolve(cluster,'PG_VERSION')))await pg.initialise();
await pg.start();
const client=pg.getPgClient();await client.connect();
for(const name of ['khojra','khojra_test']){
 const result=await client.query('SELECT 1 FROM pg_database WHERE datname=$1',[name]);
 if(!result.rowCount)await client.query(`CREATE DATABASE ${name}`);
}
await client.end();
for(const [name,file] of [['khojra','database-url.txt'],['khojra_test','test-database-url.txt']])writeFileSync(resolve(base,file),`postgresql+psycopg://khojra:${settings.password}@127.0.0.1:${settings.port}/${name}`);
console.log(`Khojra PostgreSQL ready on 127.0.0.1:${settings.port}. Press Ctrl+C to stop.`);
let stopping=false;async function stop(){if(stopping)return;stopping=true;await pg.stop();process.exit(0);}
process.on('SIGINT',stop);process.on('SIGTERM',stop);setInterval(()=>{},10000);
