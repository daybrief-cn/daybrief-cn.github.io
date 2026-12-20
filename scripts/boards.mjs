/* Call the locally installed DailyHotApi in-process, without opening a second LAN port. */
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const {default:app}=await import(pathToFileURL(resolve('dist/app.js')));
const routes=process.argv.slice(2);
const results={};
await Promise.all(routes.map(async route=>{
  try {
    const response=await app.request('/'+encodeURIComponent(route),{headers:{'user-agent':'DailyHotFetcher/2.0'}});
    if(response.ok)results[route]=await response.json();
  }catch{}
}));
process.stdout.write('\nDAILY_RESULT='+JSON.stringify(results)+'\n',()=>process.exit(0));
