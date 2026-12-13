import {readFileSync,writeFileSync} from 'node:fs';
import {extractForecast} from '../docs/shared/nict-compare.mjs';
const model=JSON.parse(readFileSync(process.argv[2],'utf8'));
if(!model.metadata?.issued_at)throw Error('Missing forecast issue timestamp');
writeFileSync(process.argv[3],JSON.stringify({issued_at:model.metadata.issued_at,rows:extractForecast(model,'tec')}));
