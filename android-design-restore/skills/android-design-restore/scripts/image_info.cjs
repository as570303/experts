#!/usr/bin/env node
'use strict';
// Print real file facts for each path: sha256, decoded format, pixel size, alpha.
// Usage: node image_info.cjs /abs/project-root rel/path1 rel/path2 ...
const {fs,path,hash,assert,safe,fail,sharpLib,LIMIT}=require('./image_common.cjs');
(async()=>{
 const [root,...rels]=process.argv.slice(2);
 assert(root&&rels.length,'usage: node image_info.cjs project-root rel-path...');
 const sharp=sharpLib(),out={};
 for(const rel of rels){
  try{
   const p=safe(root,rel),b=fs.readFileSync(p),info={sha256:hash(b),bytes:b.length};
   if(/\.xml$/i.test(p)){info.format='xml';}
   else{
    const m=await sharp(b,{failOn:'error',limitInputPixels:LIMIT}).metadata();
    Object.assign(info,{format:m.format,widthPx:m.width,heightPx:m.height,hasAlpha:!!m.hasAlpha,pages:m.pages||1});
   }
   out[rel]=info;
  }catch(e){out[rel]={error:e.message};}
 }
 console.log(JSON.stringify(out,null,2));
})().catch(fail);
