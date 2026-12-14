// Native German title. Each source cell is one GBA OBJ pixel. The stock
// engine loads this as a single compressed sheet of two 64 x 32 sprites.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const root = path.resolve(__dirname, '..');
const output = path.join(root, 'build/de');
const gfx = path.join(output, 'graphics/title_screen');
const gitDir = execFileSync('git',['rev-parse','--absolute-git-dir'],{cwd:root,encoding:'utf8'}).trim();
const rows = fs.readFileSync(path.join(__dirname, 'title-de.tiles'),'utf8').trimEnd().split(/\r?\n/);
assert.equal(rows.length, 32);
const codes = ' .1234#';
const palette = Buffer.alloc(32);
// Entry 0 is transparent. Entry 1 is charcoal, RGB555(4,4,4).
[0,4,14,20,24,27,31,28].forEach((v,i)=>palette.writeUInt16LE(v*0x421,i*2));
const sheet = Buffer.alloc(4096);
function cell(x,y) {
  if(y<0 || y>=32 || x<0 || x>=108) return 0;
  const code = codes.indexOf(rows[y][x+1]);
  assert(code>=0, 'Unknown tile at '+x+','+y);
  return code;
}
for(let y=0;y<32;y++) {
  assert.match(rows[y], /^\|[ .1234#]{108}\|$/);
  for(let x=0;x<108;x++) {
    const v=cell(x,y);
    if(v>1) {
      // No white or grey may touch transparency, including across sprite seams.
      for(const [dx,dy] of [[1,0],[-1,0],[0,1],[0,-1]])
        assert(cell(x+dx,y+dy)!==0,'Open outline at '+x+','+y);
    }
    const offset=(x>>6)*2048+(y>>3)*512+((x>>3)%8)*64+(y%8)*8+x%8;
    // The thin silver inner stroke occupies about half a pixel at GBA scale.
    // Quantize only white boundary samples, leaving the glyph shapes intact.
    const edge = v===6 && [cell(x-1,y),cell(x+1,y),cell(x,y-1),cell(x,y+1)].includes(1);
    sheet[offset]=edge ? 7 : v;
  }
}
function write(file,data) {
  if(!fs.existsSync(file) || !fs.readFileSync(file).equals(data)) fs.writeFileSync(file,data);
}
write(path.join(gfx,'smaragd_legacy.bin'),sheet);
write(path.join(gfx,'smaragd_legacy_palette.bin'),palette);
// Use the original German 4bpp sheet including the complete blinking prompt.
write(path.join(gfx,'press_start_de.png'),fs.readFileSync(path.join(gitDir,'ref-de/graphics-de/title_screen/press_start.png')));
function patch(name, replacements) {
  const dst=path.join(output,'src',name);
  let src=fs.readFileSync(dst,'utf8');
  for(const [before,after] of replacements){
    if(src.includes(after) && !src.includes(before)) continue;
    assert.equal(src.split(before).length,2,'Unexpected title source: '+before);
    src=src.replace(before,after);
  }
  write(dst,Buffer.from(src));
}
patch('graphics.c',[
  ['title_screen/emerald_version.gbapal','title_screen/smaragd_legacy_palette.bin'],
  ['title_screen/emerald_version.8bpp.lz','title_screen/smaragd_legacy.bin.lz'],
  ['title_screen/press_start.gbapal','title_screen/press_start_de.gbapal'],
  ['title_screen/press_start.4bpp.lz','title_screen/press_start_de.4bpp.lz']
]);
patch('title_screen.c',[
  ['#define VERSION_BANNER_Y 2','#define VERSION_BANNER_Y 4'],
  ['#define VERSION_BANNER_Y_GOAL 66','#define VERSION_BANNER_Y_GOAL 68']
]);
