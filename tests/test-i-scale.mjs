import {test} from 'node:test';import assert from 'node:assert/strict';import {label,rowIndex,medianSeries,stormSheets} from '../docs/shared/i-scale.mjs';
test('labels and missing',()=>{assert.equal(label(null),'欠測');assert.equal(label(-3),'In3');assert.equal(label(0),'I0');assert.equal(label(3),'Ip3')});
test('median is station and time-specific',()=>{const t='2026-12-13T00:00:00Z',ms=Date.parse(t);const ix=rowIndex({rows:[{station:'WAKKANAI',valid_at:t,median_mhz:8}]});assert.equal(medianSeries([{ms}], 'WAKKANAI',ix).points[0].y,8);assert.equal(medianSeries([{ms}],'OKINAWA',ix).points[0].y,null)});
test('empty export',()=>{assert.equal(stormSheets(null).length,3);assert.equal(stormSheets(null)[0].rows.length,1)});
