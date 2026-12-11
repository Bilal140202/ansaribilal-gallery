/* Prints what the studio would produce for a set of instructions.
   node tools/test-compose.js ["your instruction"] */
const fs = require('fs'), path = require('path');
const C = require('../studio/compose.js');
const D = path.join(__dirname, '..', 'data', 'assist');
const lib = JSON.parse(fs.readFileSync(path.join(D, 'library.json')));
const lex = JSON.parse(fs.readFileSync(path.join(D, 'lexicon.json')));

const args = process.argv.slice(2);
const list = args.length ? args : [
  'a cat as a knight in a rainy city at night',
  'cyberpunk girl',
  'perfume bottle on wet marble, luxury ad',
  'logo for a coffee brand called Momo',
  'a samurai standing in a bamboo forest',
  'my dog wearing sunglasses on a beach',
  'anime girl with blue hair in a school uniform',
  'a poster for a techno festival in Berlin',
  'watercolor painting of a lighthouse in a storm',
  'a 3d character of a friendly robot chef',
  'wide shot of a desert highway at sunset',
  'portrait of an old fisherman, weathered face',
  'a cozy coffee shop interior, morning light',
  'sneaker product shot floating in mid air',
  'a dragon guarding a mountain temple',
];
for (const ins of list) {
  const r = C.route(ins, lib, lex);
  console.log('\n### ' + ins + '   -> ' + r.best + '  [' + r.ranked.join(', ') + ']');
  for (const len of ['short', 'standard', 'detailed']) {
    const out = C.compose(ins, lib, { lex, length: len, seed: 1 });
    console.log('  ' + len.padEnd(8) + ': ' + out.text + '   [' + out.aspect + ']');
  }
}
