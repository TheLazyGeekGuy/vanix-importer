// Read-only oracle: pure MIDI parser AND document validator shipped by VANIX.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const crypto = require('node:crypto');
const bundlePath = process.argv[3] || process.env.VANIX_VALIDATOR_BUNDLE;
if (!bundlePath) throw Error('Specify the installed VANIX JavaScript bundle as the second argument');
const bundle = path.basename(bundlePath);
const source = fs.readFileSync(bundlePath, 'utf8');
const start = source.indexOf('var ri=[49,46,48,48,98,0]');
const end = source.indexOf('var _i=', start);
if (start < 0 || end < 0) throw Error('VANIX parser changed: inspect before validation');
const context = vm.createContext({TextEncoder, TextDecoder, atob, btoa, crypto: crypto.webcrypto});
vm.runInContext(source.slice(start, end), context, {timeout: 1000});
const categoryStart = source.indexOf('Ra=[...La');
const schemaStart = source.indexOf('function Ua(e){throw Error(e)}', categoryStart);
const schemaEnd = source.indexOf('async function co(', schemaStart);
if (schemaStart < 0 || schemaEnd < 0) throw Error('VANIX document schema changed: inspect before validation');
const nativeCategories = ['piano','chromatic-percussion','organs','guitar','basses','strings','ensemble','brass','reed','pipe','leads','pads','synth-fx','ethnic','percussion','soundfx','drums','synth-comp','vocal','combination','material-wave','rhythms','ambient','arps','bells','chords','digital-waves','keys','mpe','plucks','poly','splits-layers','templates','tuned-percussion'];
context.nativeCategories = nativeCategories;
vm.runInContext(`var Na='isla.vanix.preset',Pa='isla.vanix.collection';
  var Ba=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
  var Va=/^[0-9a-f]{64}$/,Ha=new Set(nativeCategories);
  function Vn(){throw Error('Macro-name extension requires additional native validation');}
  function Gn(){throw Error('Voice-limit extension requires additional native validation');}
  function Xn(){throw Error('LFO-tempo extension requires additional native validation');}
  function ti(){throw Error('Fine-control extension requires additional native validation');}`,context);
vm.runInContext(source.slice(schemaStart, schemaEnd), context, {timeout: 1000});
const folder = process.argv[2] || path.join(__dirname, 'converted-v2', 'Presets');
function* presetFiles(directory) {
  for (const entry of fs.readdirSync(directory, {withFileTypes: true})) {
    const full = path.join(directory, entry.name);
    if (entry.isDirectory()) yield* presetFiles(full);
    else if (entry.name.endsWith('.vanixpreset')) yield full;
  }
}
let checked = 0;
function checkText(value, key = '') {
  if (typeof value === 'string') {
    const bad = key === 'comments' ? /[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]/ : /[\x00-\x1f\x7f-\x9f]/;
    if (bad.test(value)) throw Error('Invalid control character in preset text: ' + key);
    if (/\p{Cf}/u.test(value)) throw Error('Hidden format character in preset text: ' + key);
    if (key === 'tags' && Buffer.byteLength(value, 'utf8') > 32) throw Error('Preset tag exceeds conservative 32-byte limit');
  } else if (Array.isArray(value)) {
    if (key === 'tags' && value.length > 32) throw Error('Preset tags exceed conservative 32-item limit');
    value.forEach(v => checkText(v, key));
  }
  else if (value && typeof value === 'object') Object.entries(value).forEach(([k, v]) => checkText(v, k));
}
async function main() {
for (const name of presetFiles(folder)) {
  checkText(path.basename(name), 'filename');
  const fileBytes = fs.readFileSync(name);
  const preset = JSON.parse(new TextDecoder('utf-8', {fatal:true}).decode(fileBytes));
  for (const key of ['metadata', 'collection', 'origin']) checkText(preset[key], key);
  context.inputBytes = Uint8Array.from(fileBytes);
  try { await vm.runInContext('oo(inputBytes)',context,{timeout:1000}); }
  catch (error) { throw Error(name + ': ' + error.message); }
  checked++;
}
console.log(JSON.stringify({parserBundle: bundle, parserSha256: crypto.createHash('sha256').update(source).digest('hex'), presetsAccepted: checked, nativeDocumentValidation:true, unsupportedExtensions:'rejected, never bypassed'}));
}
main().catch(error => { console.error(error.message); process.exitCode = 1; });
