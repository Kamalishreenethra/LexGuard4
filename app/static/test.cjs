const test=require('node:test');const assert=require('node:assert/strict');const {analyze,rules}=require('./engine.js');
test('neutral input has zero cues',()=>assert.equal(analyze('The meeting starts Monday.').score,0));
test('matches preserve offsets and category',()=>{const r=analyze('Please ACT NOW. Experts agree.');assert.equal(r.matches.length,2);for(const m of r.matches)assert.equal(r.text.slice(m.start,m.end),m.phrase);assert.equal(r.points,5);});
test('repeated matches count but weights cap',()=>{const r=analyze('Act now. '.repeat(20));assert.equal(r.matches.length,20);assert.equal(r.points,9);});
test('bounded score',()=>{const phrases=['act now','experts agree','zero risk','everyone knows','you will regret','no other choice','only an idiot','secret truth'];const r=analyze(phrases.join('. ').concat('. ').repeat(5));assert.equal(r.score,100);assert.equal(r.groups.length,rules.length);});
test('reject empty and excessive input',()=>{assert.throws(()=>analyze('  '));assert.throws(()=>analyze('x'.repeat(20001)));assert.throws(()=>analyze(null));});
test('apostrophes and case',()=>assert.equal(analyze('THEY DON’T WANT YOU TO KNOW').matches.length,1));
test('html is treated as text',()=>assert.equal(analyze('<script>alert(1)</script>').matches.length,0));
