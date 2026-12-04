import http from 'k6/http';
import {check,sleep} from 'k6';
export const options={stages:[{duration:'1m',target:50},{duration:'5m',target:50},{duration:'1m',target:0}],thresholds:{http_req_duration:['p(95)<=2000'],http_req_failed:['rate<0.01']}};
export default function(){
  const r=http.get(__ENV.BASE_URL+'/api/expedientes/'+__ENV.EXPEDIENTE);
  check(r,{'expediente consultado':v=>v.status===200 && v.json('expediente')===__ENV.EXPEDIENTE});
  sleep(0.2);
}
