// k6: run only against this owned Compose demo. One unique synthetic account per VU.
import http from 'k6/http';
import { check, sleep } from 'k6';
import { SharedArray } from 'k6/data';
const accounts = new SharedArray('ephemeral accounts', () => JSON.parse(open(__ENV.LOAD_ACCOUNTS || './load-accounts.json')));
export const options = {scenarios:{concurrent:{executor:'per-vu-iterations',vus:50,iterations:1,maxDuration:'90s'}},thresholds:{http_req_failed:['rate<0.01'],http_req_duration:['p(95)<1000']}};
const base=__ENV.BASE_URL||'http://127.0.0.1:8080';
export default function(){
  const account=accounts[__VU-1];
  const r=http.post(base+'/api/generate',JSON.stringify({prompt:'Fictional k6 product'}),{headers:{'Content-Type':'application/json','Authorization':'Bearer '+account.token,'Idempotency-Key':account.key}});
  check(r,{'accepted immediately':res=>res.status===202,'job ID returned':res=>!!res.json('job_id')});
  sleep(0.1);
}
