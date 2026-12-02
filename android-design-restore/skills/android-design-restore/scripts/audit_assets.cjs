#!/usr/bin/env node
'use strict';
// Audit declared Android drawable assets: real format, decodability, hash, size, alpha, density folder,
// logical-dp vs pixel consistency, legal resource names and name collisions.
// XML drawables are reported NOT_CHECKED (aapt2 validates them during the Android build) and do not change
// the overall status. Usage: node audit_assets.cjs /abs/asset-manifest.json /abs/project-root
const {fs,path,json,hash,assert,finite,safe,fail,sharpLib,LIMIT}=require('./image_common.cjs');
(async()=>{
 const [manifest,root]=process.argv.slice(2);
 assert(manifest&&root,'usage: node audit_assets.cjs manifest.json project-root');
 const d=json(manifest),sharp=sharpLib();
 assert(d.schemaVersion==='1.0'&&typeof d.snapshotId==='string'&&d.snapshotId,'schemaVersion=1.0 and snapshotId required');
 assert(Array.isArray(d.assets)&&d.assets.length,'nonempty assets required');
 const ids=new Set(),names=new Map(),hashes=new Map(),results=[];
 const ratios={mdpi:1,hdpi:1.5,xhdpi:2,xxhdpi:3,xxxhdpi:4};
 for(const a of d.assets){
  try{
   assert(a&&typeof a==='object','asset must be object');
   assert(typeof a.assetId==='string'&&a.assetId&&!ids.has(a.assetId),'assetId missing/duplicate');ids.add(a.assetId);
   assert(Array.isArray(a.sourceNodeIds)&&a.sourceNodeIds.length&&a.sourceNodeIds.every(x=>typeof x==='string'&&x),'sourceNodeIds required');
   assert(['originalImage','renderedNode','projectResource'].includes(a.sourceKind),'invalid sourceKind');
   assert(Array.isArray(a.callsites)&&a.callsites.length&&a.callsites.every(x=>typeof x==='string'&&x.trim()),'no callsite found: asset is not referenced');
   for(const k of ['bakedEffects','runtimeEffects'])assert(Array.isArray(a[k])&&a[k].every(x=>typeof x==='string'),'effects must be string arrays');
   assert(!a.bakedEffects.some(x=>a.runtimeEffects.includes(x)),'effect both baked and runtime (applied twice)');
   const p=safe(root,a.path),base=path.basename(p),b=fs.readFileSync(p);
   assert(/^[a-z][a-z0-9_]*(\.9)?\.(png|webp|jpg|jpeg|xml)$/.test(base),'invalid Android resource filename');
   assert(b.length,'empty file');
   assert(typeof a.sha256==='string'&&hash(b)===a.sha256,'source hash mismatch');
   const slot=path.dirname(a.path)+'/'+base.replace(/(\.9)?\.[^.]+$/,'');
   assert(!names.has(slot)||names.get(slot)===a.path,'same Android resource name has conflicting extensions');names.set(slot,a.path);
   if(base.endsWith('.xml')){
    results.push({assetId:a.assetId,status:'NOT_CHECKED',reason:'XML drawable is validated by the Android build (aapt2)'});continue;
   }
   const m=await sharp(b,{failOn:'error',limitInputPixels:LIMIT}).metadata();
   await sharp(b,{failOn:'error',limitInputPixels:LIMIT}).raw().toBuffer();
   assert((m.pages||1)===1,'animated asset requires separate validation');
   const ext=path.extname(base).slice(1).replace('jpg','jpeg');
   assert(m.format===ext&&a.format===m.format,`extension .${ext} but decoded format is ${m.format}`);
   assert(a.widthPx===m.width&&a.heightPx===m.height,'pixel dimensions mismatch');
   assert(typeof a.hasAlpha==='boolean'&&a.hasAlpha===!!m.hasAlpha,'alpha declaration mismatch');
   assert(finite(a.logicalWidthDp)&&a.logicalWidthDp>0&&finite(a.logicalHeightDp)&&a.logicalHeightDp>0,'positive logical dimensions required');
   assert(a.density==='nodpi'||Object.hasOwn(ratios,a.density),'bitmap must live in a density folder (drawable-xxhdpi etc.), found: '+a.density);
   const folder=path.basename(path.dirname(p)).split('-');
   const declared=folder.find(x=>Object.hasOwn(ratios,x)||x==='nodpi');
   assert(declared===a.density,'density folder missing or mismatches manifest');
   const warnings=[];
   if(a.density!=='nodpi'){
    const nine=base.endsWith('.9.png');
    const w=nine?m.width-2:m.width,h=nine?m.height-2:m.height,r=ratios[a.density];
    // Allow 1px rounding per edge: exporters round fractional logical sizes.
    assert(Math.abs(w-a.logicalWidthDp*r)<=Math.max(1,r/2)&&Math.abs(h-a.logicalHeightDp*r)<=Math.max(1,r/2),
     `logical size ${a.logicalWidthDp}x${a.logicalHeightDp}dp does not match ${w}x${h}px at ${a.density} (x${r})`);
   }else warnings.push('nodpi: callsite size/crop must be checked on device');
   if(base.endsWith('.9.png'))warnings.push('9-patch markers/stretch behavior require Android validation');
   if(hashes.has(a.sha256))warnings.push('duplicate bytes of '+hashes.get(a.sha256));
   hashes.set(a.sha256,a.assetId);
   results.push({assetId:a.assetId,status:'PASS',warnings,scope:'file_metadata_only'});
  }catch(e){results.push({assetId:a&&a.assetId||null,status:'FAIL',reason:e.message});}
 }
 const status=results.some(x=>x.status==='FAIL')?'FAIL':results.some(x=>x.status==='BLOCKED')?'BLOCKED':'PASS';
 console.log(JSON.stringify({status,scope:'static_bitmap_file_audit',results},null,2));
 process.exitCode=status==='PASS'?0:status==='FAIL'?1:2;
})().catch(fail);
