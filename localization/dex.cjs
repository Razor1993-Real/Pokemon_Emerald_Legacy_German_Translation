const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const root=path.resolve(__dirname,'..'), out=path.join(root,'build/de');
const hg='graphics/pokedex/hgss/HGSS_';
const read=f=>fs.readFileSync(path.join(root,f));
const gfx=path.join(out,'tools/gbagfx/gbagfx.exe');
const msys=process.env.EMERALD_MSYS2 || path.join(process.env.LOCALAPPDATA,'EmeraldLegacyBuild/msys64');
process.env.PATH=[path.join(msys,'ucrt64/bin'),path.join(msys,'usr/bin'),process.env.PATH].join(';');
const temp=path.join(root,'build/dex-source.4bpp');
function unpack(file){
  execFileSync(gfx,[file,temp],{cwd:root,stdio:'pipe'});
  return [...fs.readFileSync(temp)].flatMap(b=>[b&15,b>>4]);
}
const tiles=k=>unpack(hg+'tileset_'+k+'.png');
function map(k){let b=read(hg+'tilemap_'+k+'.bin'); return Array.from({length:b.length/2},(_,i)=>b.readUInt16LE(i*2))}
function index(x,y,m,w=32){
  let t=m?m[(y>>3)*w+(x>>3)]:(y>>3)*w+(x>>3);
  return (t&1023)*64+((y&7)^((t&2048)?7:0))*8+((x&7)^((t&1024)?7:0));
}

function write(f,b){
 const dst=path.join(out,f);
 if(!fs.existsSync(dst)||!fs.readFileSync(dst).equals(b))fs.writeFileSync(dst,b);
}
function packed(a){
 assert.equal(a.length%64,0);
 return Buffer.from(Array.from({length:a.length/2},(_,i)=>a[2*i]|a[2*i+1]<<4));
}
const patches=[];
function emit(f,bytes){
 const de=f.split('.')[0]+'_de.bin';
 write(de,bytes);
 patches.push([f,de]);
}
function cut(a,m,x,y,w,h,ink,stride=32){
 return Array.from({length:h},(_,j)=>Array.from({length:w},(_,i)=>a[index(x+i,y+j,m,stride)]===ink?'#':'-').join(''));
}
function collect(font,a,m,word,x,y,w,h,ink,stride=32){
 for(let c of word){
  const n=typeof w==='number'?w:w[c]||6;
  font[c]=cut(a,m,x,y,n,h,ink,stride);
  x+=n+1;
 }
}
function draw(put,font,text,x,y,ink,outline,halo=false){
 let points=[];
 for(let c of text){
  if(c===' '){x+=3;continue}
  assert(font[c],c);
  font[c].forEach((row,j)=>[...row].forEach((v,i)=>{if(v==='#')points.push([x+i,y+j])}));
  x+=font[c][0].length+1;
 }
 for(let [i,j] of points)for(let dx=halo?-1:0;dx<=1;dx++)for(let dy=halo?-1:0;dy<=1;dy++)put(i+dx,j+dy,outline);
 for(let [i,j] of points)put(i,j,ink);
 return x-1;
}
function pattern(...rows){return rows.map(r=>r.replaceAll('.','-'))}
// Repack the affected cells, keeping palette bits and untouched map entries.
function sheet(k,views,paint){
 const a=tiles(k), jobs=[], used=new Set([0]);
 for(let [n,arg] of views){
  let name=n==='SelectBar'?hg+n+'.bin':hg+'tilemap_'+n+'.bin';
  let b=read(name),m=Array.from({length:b.length/2},(_,i)=>b.readUInt16LE(i*2));
  let edits=new Map();
  function put(x,y,v){
   const t=(y>>3)*32+(x>>3);
   if(!edits.has(t))edits.set(t,Array.from({length:64},(_,i)=>a[index((x&~7)+(i&7),(y&~7)+(i>>3),m)]));
   edits.get(t)[(y&7)*8+(x&7)]=v;
  }
  paint(put,arg);
  m.forEach((v,t)=>{if(!edits.has(t))used.add(v&1023)});
  jobs.push({b,name,m,edits});
 }
 let ids=new Map();
 for(let {b,name,m,edits} of jobs){
  for(let [t,p] of edits){
   assert(p.every(v=>Number.isInteger(v)&&v>=0&&v<16));
   let key=p.join(',');
   if(!ids.has(key)){
    let id=1;while(used.has(id))id++;
    assert(id<256,k);
    used.add(id);ids.set(key,id);
    a.splice(id*64,64,...p);
   }
   b.writeUInt16LE((m[t]&0xf000)|ids.get(key),t*2);
  }
  emit(name,b);
 }
 emit(hg+'tileset_'+k+'.4bpp',packed(a));
}
const tab={}, info=tiles('menu1'), im=map('info_screen');
for(let [s,x] of [['AREA',57],['STATS',93],['EVO',137],['CRY',166],['SIZE',195]])collect(tab,info,im,s,x,3,{I:4},8,6);
collect(tab,info,im,'INFO',22,3,{I:4},8,1);
tab.G=pattern('.####.','######','##..##','##....','##.###','##..##','######','.####.');
tab.B=pattern('#####.','######','##..##','#####.','#####.','##..##','######','#####.');
tab.W=pattern('##..##','##..##','##..##','##..##','######','######','######','.####.');
tab.U=pattern('##..##','##..##','##..##','##..##','##..##','##..##','######','.####.');
tab['.']=pattern('..','..','..','..','..','..','##','##');
tab['Ö']=pattern('##..##','......','.####.','######','##..##','##..##','######','.####.');
function tabs(put,active){
 for(let x=17;x<224;x++)for(let y=1;y<=12;y++)put(x,y,7);
 let x=18;
 for(let [i,s] of ['INFO','GEBIET','WERTE','ENTW.','RUF','GRÖSSE'].entries()){
  x=draw(put,tab,s,x,3,i===active?1:6,i===active?15:9,true)+3;
 }
 assert(x-3<=223);
}
sheet('menu1',[['info_screen',0],['SelectBar',1],['stats_screen',2]],tabs);
sheet('menu2',[['evo_screen',3]],tabs);
sheet('menu3',[['cry_screen',4],['size_screen',5]],tabs);

const search={}, sg=tiles('menu_search'),sm=map('search_screen_national');
for(let [s,x,y] of [['SHIFT',53,4],['NAME',8,20],['COLOR',5,36],['TYPE',8,52],['ORDER',5,68],['MODE',8,84]])collect(search,sg,sm,s,x,y,5,7,3);
search.U=pattern('#...#','#...#','#...#','#...#','#...#','#...#','.###.');
search.B=pattern('####.','#...#','#...#','####.','#...#','#...#','####.');
search['.']=pattern('.','.','.','.','.','.','#');
sheet('menu_search',[['search_screen_hoenn',false],['search_screen_national',true]],(put,national)=>{
 function label(x,y,s){
  let bg=y===4?8:10;
  for(let i=5;i<35;i++)for(let j=y;j<=y+7;j++)put(x+i,j,bg);
  let width=[...s].reduce((n,c)=>n+search[c][0].length+1,0);
  draw(put,search,s,x+Math.floor((40-width)/2),y,3,bg+1);
 }
 label(0,4,'SUCHE');label(48,4,'MODUS');label(96,4,'ENDE');
 label(0,36,'FARBE');label(0,52,'TYP');label(0,68,'SORT.');
 if(national)label(0,84,'MODUS');
});
const thin={};
const list={},lg=tiles('menu_list'),lm=map('start_menu_search_results');
for(let [s,x,y] of [['BACK',144,11],['TO',171,11],['LIST',186,11],['P',183,27],['M',201,43],['POKéDEX',186,59],['CLOSE',144,75]])collect(list,lg,lm,s,x,y,5,9,15);
list.U=pattern('#...#','#...#','#...#','#...#','#...#','#...#','#...#','#...#','.###.');
list.Z=pattern('#####','....#','...#.','...#.','..#..','.#...','.#...','#....','#####');
list.R=pattern('####.','#...#','#...#','#...#','####.','#.#..','#..#.','#..#.','#...#');
list.N=pattern('#...#','##..#','##..#','#.#.#','#.#.#','#..##','#..##','#...#','#...#');
list.H=pattern('#...#','#...#','#...#','#...#','#####','#...#','#...#','#...#','#...#');
sheet('menu_list',[['list_screen','main'],['list_screen_underlay'],['start_menu',false],['start_menu_search_results',true]],(put,results)=>{
 if(results===undefined)return;
 if(results==='main'){
  const source=map('list_screen');
  collect(thin,lg,source,'SEARCH',150,150,4,9,15);
  thin.U=pattern('#..#','#..#','#..#','#..#','#..#','#..#','#..#','#..#','.##.');
  for(let x=150;x<180;x++)for(let y=150;y<160;y++)put(x,y,y===152?4:1);
  draw(put,thin,'SUCHE',153,150,15,4);
  // Two dots above the existing U, with a clear row before its verticals.
  for(let x=134;x<140;x++)for(let y=150;y<160;y++)put(x,y,y===152?4:1);
  draw(put,{'Ü':pattern('#...#','.....','#...#','#...#','#...#','#...#','#...#','#...#','.###.')},'Ü',134,150,15,4);
  return;
 }
 const rows=['ZUR LISTE','LISTENSTART','LISTENENDE'];
 if(results)rows.push('ZUM POKéDEX');
 rows.push('SCHLIESSEN');
 rows.forEach((s,i)=>{
  let y=11+i*16;
  for(let k=144;k<232;k++)for(let j=y;j<y+10;j++)put(k,j,1);
  assert(draw(put,list,s,144,y,15,3)<232);
 });
});
const ui=tiles('interface'),sprite=w=>(x,y,c)=>{ui[index(x,y,null,w)]=c};
collect(thin,ui,null,'SEARCH',0,83,4,9,1,4);
thin.U=pattern('#..#','#..#','#..#','#..#','#..#','#..#','#..#','#..#','.##.');
for(let x=0;x<32;x++)for(let y=83;y<=92;y++)sprite(4)(x,y,0);
draw(sprite(4),thin,'SUCHE',3,83,1,15);
for(let x=18;x<24;x++)for(let y=113;y<=124;y++)sprite(4)(x,y,0);
draw(sprite(4),{'Ü':pattern('#...#','.....','#...#','#...#','#...#','#...#','#...#','#...#','#...#','#...#','.###.')},'Ü',18,113,1,15);
const counts={...search,G:pattern('.###.','#...#','#....','#.###','#...#','#...#','.###.')};
for(let [y,s] of [[70,'GES.'],[102,'GEF.']]){
 for(let x=16;x<40;x++)for(let j=y;j<y+8;j++)sprite(8)(x,j,0);
 draw(sprite(8),counts,s,16,y,15,4);
}
emit(hg+'tileset_interface.4bpp',packed(ui));
const bars=unpack('graphics/pokedex/hgss/stat_bars.png'),stat={};
for(let [i,s] of ['HP','AT','DE','SA','SD','SP'].entries())collect(stat,bars,null,s,0,1+i*10,4,7,14,8);
stat.K=pattern('#..#','#..#','#.#.','##..','#.#.','#..#','#..#');
stat.N=pattern('#..#','##.#','##.#','#.##','#.##','#..#','#..#');
stat.V=pattern('#..#','#..#','#..#','#..#','#..#','#..#','.##.');
stat.I=pattern('####','.#..','.#..','.#..','.#..','.#..','####');
const bar=(x,y,c)=>{bars[index(x,y,null,8)]=c};
for(let [i,s] of ['KP','AN','VE','SA','SV','IN'].entries()){
 for(let j=1;j<=8;j++)for(let x=0;x<10;x++)bar(x,i*10+j,0);
 draw(bar,stat,s,0,i*10+1,14,15);
}
emit('graphics/pokedex/hgss/stat_bars.4bpp',packed(bars));
for(let f of ['src/graphics.c','src/pokedex_plus_hgss.c']){
 let src=fs.readFileSync(path.join(out,f),'utf8');
 for(let [from,to] of patches){
  if(from.includes('stat_bars')!==f.includes('plus_hgss'))continue;
  assert(src.includes(from)||src.includes(to),from);
  src=src.replace(from,to);
 }
 write(f,Buffer.from(src));
}
console.log(patches.length+' German Pokédex resources');


// Three-way merge at native 8x8, 4bpp tile boundaries. The German base
// supplies the labels. Legacy contributes its six EV/IV indicators.
const refs=execFileSync('git',['rev-parse','--absolute-git-dir'],{cwd:root,encoding:'utf8'}).trim();
const summary=dir=>packed(unpack(path.join(dir,'summary_screen/tiles.png')));
const english=summary(path.join(refs,'ref-de/graphics'));
const german=summary(path.join(refs,'ref-de/graphics-de'));
const legacy=summary('graphics');
assert.equal(english.length,legacy.length);
assert.equal(german.length,legacy.length);
const keep=[];
for(let i=0;i<legacy.length;i+=32){
 const tile=legacy.subarray(i,i+32);
 if(tile.equals(english.subarray(i,i+32)))continue;
 assert(german.subarray(i,i+32).equals(english.subarray(i,i+32)),'Conflicting summary tile '+i/32);
 tile.copy(german,i);
 keep.push(i/32);
}
assert.deepEqual(keep,[218,219,220,221,222,223]);
write('graphics/summary_screen/tiles_de.bin',german);
// Merge German font symbols (including AP) without modifying Legacy glyphs.
let fontSource=fs.readFileSync(path.join(out,'src/fonts.c'),'utf8');
for(const name of ['normal','small','narrow','short','small_narrow']){
 const input='fonts/latin_'+name+'.png';
 const compile=dir=>{
  const file=path.join(root,'build/menu-source.latfont');
  execFileSync(gfx,[path.join(dir,input),file],{cwd:root,stdio:'pipe'});
  return fs.readFileSync(file);
 };
 const a=compile(path.join(refs,'ref-de/graphics')), b=compile(path.join(refs,'ref-de/graphics-de')), c=compile('graphics');
 assert.equal(a.length,512*64);
 assert.equal(a.length,b.length);
 assert.equal(a.length,c.length);
 for(let i=0;i<a.length;i+=64){
  const old=a.subarray(i,i+64),de=b.subarray(i,i+64);
  if(de.equals(old))continue;
  assert(c.subarray(i,i+64).equals(old),'Conflicting font glyph '+name+' '+i/64);
  de.copy(c,i);
 }
 const target='graphics/fonts/'+name+'_de.bin';
 write(target,c);
 fontSource=fontSource.replace('graphics/fonts/'+name+'.latfont',target);
 assert(fontSource.includes(target));
}
write('src/fonts.c',Buffer.from(fontSource));
const src=fs.readFileSync(path.join(out,'src/graphics.c'),'utf8');
const updated=src.replace('summary_screen/tiles.4bpp.lz','summary_screen/tiles_de.bin.lz');
assert(updated.includes('summary_screen/tiles_de.bin.lz'));
write('src/graphics.c',Buffer.from(updated));
