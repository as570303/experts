#!/usr/bin/env node
'use strict';
// Compare a baseline (design or accepted screenshot) with an actual device screenshot.
// Usage: node compare_screenshots.cjs /abs/baseline.png /abs/actual.png /abs/config.json /abs/new-output-dir
//
// alignment.mode:
//   exact    - both images must already have identical size (regression / stability checks)
//   fitWidth - crop the declared top/bottom bands, then scale the baseline uniformly to the actual width and
//              compare the overlapping height. The scale factor is recorded; nothing is shifted or warped.
// Output: report.json, overlay.png, heatmap.png (red = error x4, blue = mask), side-by-side.png
// (baseline | actual | heatmap). Numbers locate differences; they are not a UI acceptance verdict.
const {fs,path,json,hash,assert,finite,atomicNew,fail,sharpLib,raster}=require('./image_common.cjs');
(async()=>{
 const [baseline,actual,config,outdir]=process.argv.slice(2);
 assert(outdir,'usage: node compare_screenshots.cjs baseline.png actual.png config.json new-output-dir');
 const c=json(config),sharp=sharpLib();
 assert(c.schemaVersion==='1.0'&&typeof c.snapshotId==='string'&&c.snapshotId,'schemaVersion/snapshotId required');
 assert(c.environmentConfirmed===true&&c.colorSpace==='srgb','confirm environment and sRGB comparison space first');
 assert(['design','regression','stability'].includes(c.comparisonType),'invalid comparisonType');
 assert(Array.isArray(c.masks)&&finite(c.maxMaskFraction)&&c.maxMaskFraction>=0&&c.maxMaskFraction<1,'mask policy required');
 assert(!fs.existsSync(outdir),'output directory must not exist');
 const al=Object.assign({mode:'exact',baselineCropTop:0,baselineCropBottom:0,actualCropTop:0,actualCropBottom:0},c.alignment||{});
 assert(['exact','fitWidth'].includes(al.mode),'alignment.mode must be exact or fitWidth');
 for(const k of ['baselineCropTop','baselineCropBottom','actualCropTop','actualCropBottom'])assert(Number.isInteger(al[k])&&al[k]>=0,k+' must be a non-negative integer');
 const allowIcc=c.allowIcc!==false;
 const bb=fs.readFileSync(baseline),ab=fs.readFileSync(actual);
 let a=await raster(sharp,bb,{allowIcc}),b=await raster(sharp,ab,{allowIcc});
 const original={baseline:[a.info.width,a.info.height],actual:[b.info.width,b.info.height]};
 async function crop(img,top,bottom){
  const h=img.info.height-top-bottom;assert(h>0,'crop removes the whole image');
  if(!top&&!bottom)return img;
  const r=await sharp(img.data,{raw:{width:img.info.width,height:img.info.height,channels:4}}).extract({left:0,top,width:img.info.width,height:h}).raw().toBuffer({resolveWithObject:true});
  return {...img,data:r.data,info:r.info};
 }
 a=await crop(a,al.baselineCropTop,al.baselineCropBottom);b=await crop(b,al.actualCropTop,al.actualCropBottom);
 let scale=1;
 if(al.mode==='fitWidth'){
  scale=b.info.width/a.info.width;
  if(scale!==1){
   const r=await sharp(a.data,{raw:{width:a.info.width,height:a.info.height,channels:4}}).resize({width:b.info.width,kernel:'lanczos3'}).raw().toBuffer({resolveWithObject:true});
   a={...a,data:r.data,info:r.info};
  }
  const h=Math.min(a.info.height,b.info.height);
  async function top(img){if(img.info.height===h)return img;const r=await sharp(img.data,{raw:{width:img.info.width,height:img.info.height,channels:4}}).extract({left:0,top:0,width:img.info.width,height:h}).raw().toBuffer({resolveWithObject:true});return {...img,data:r.data,info:r.info};}
  a=await top(a);b=await top(b);
 }
 const w=a.info.width,h=a.info.height;
 assert(w===b.info.width&&h===b.info.height,'image dimensions differ; use alignment.mode=fitWidth for design comparison');
 const rois=Array.isArray(c.rois)&&c.rois.length?c.rois:(()=>{
  const t=c.defaultThresholds;assert(t&&typeof t==='object','rois or defaultThresholds required');
  return [{id:'full',nodeIds:['frame'],x:0,y:0,width:w,height:h,...t}];
 })();
 function rect(r){assert(r&&['x','y','width','height'].every(k=>Number.isInteger(r[k]))&&r.x>=0&&r.y>=0&&r.width>0&&r.height>0&&r.x+r.width<=w&&r.y+r.height<=h,'invalid/out-of-bounds rectangle '+JSON.stringify(r));}
 const mask=new Uint8Array(w*h);
 for(const m of c.masks){rect(m);assert(typeof m.reason==='string'&&m.reason.trim()&&Array.isArray(m.nodeIds)&&m.nodeIds.length,'mask requires reason and nodeIds');for(let y=m.y;y<m.y+m.height;y++)for(let x=m.x;x<m.x+m.width;x++)mask[y*w+x]=1;}
 const masked=mask.reduce((s,v)=>s+v,0);
 assert(masked/(w*h)<=c.maxMaskFraction,'global masked area exceeds budget');
 function err(i){let e=0;for(const bg of [0,255])for(let k=0;k<3;k++){
  const av=(a.data[i+k]*a.data[i+3]+bg*(255-a.data[i+3]))/255,bv=(b.data[i+k]*b.data[i+3]+bg*(255-b.data[i+3]))/255;e=Math.max(e,Math.abs(av-bv));}return e;}
 const ids=new Set(),regions=[];
 for(const r of rois){
  rect(r);assert(typeof r.id==='string'&&r.id&&!ids.has(r.id),'ROI ids must be unique');ids.add(r.id);
  assert(Number.isInteger(r.pixelTolerance)&&r.pixelTolerance>=0&&r.pixelTolerance<=255,'invalid pixelTolerance');
  assert(finite(r.maxChangedFraction)&&r.maxChangedFraction>=0&&r.maxChangedFraction<=1,'invalid maxChangedFraction');
  assert(finite(r.maxMeanError)&&r.maxMeanError>=0&&r.maxMeanError<=255,'invalid maxMeanError');
  let count=0,changed=0,total=0,localMasked=0,max=0;
  for(let y=r.y;y<r.y+r.height;y++)for(let x=r.x;x<r.x+r.width;x++){
   const p=y*w+x;if(mask[p]){localMasked++;continue;}count++;
   const e=err(p*4);total+=e;max=Math.max(max,e);if(e>r.pixelTolerance)changed++;
  }
  assert(count>0&&localMasked/(r.width*r.height)<=c.maxMaskFraction,'ROI masked area exceeds budget or leaves no pixels');
  const fraction=changed/count,mean=total/count;
  regions.push({id:r.id,nodeIds:r.nodeIds||[],rect:[r.x,r.y,r.width,r.height],comparedPixels:count,maskedPixels:localMasked,
   changedFraction:+fraction.toFixed(5),meanMaxCompositeError:+mean.toFixed(3),maxCompositeError:+max.toFixed(1),
   thresholds:{pixelTolerance:r.pixelTolerance,maxChangedFraction:r.maxChangedFraction,maxMeanError:r.maxMeanError},
   status:fraction<=r.maxChangedFraction&&mean<=r.maxMeanError?'PASS':'FAIL'});
 }
 // Row bands: where along the page the differences concentrate (helps locate layout shifts).
 const bandH=Math.max(1,Math.round(h/20)),bands=[];
 for(let y0=0;y0<h;y0+=bandH){let ch=0,n=0;const y1=Math.min(h,y0+bandH);
  for(let y=y0;y<y1;y++)for(let x=0;x<w;x++){const p=y*w+x;if(mask[p])continue;n++;if(err(p*4)>(rois[0].pixelTolerance||0))ch++;}
  bands.push({y:y0,height:y1-y0,changedFraction:n?+(ch/n).toFixed(4):0});}
 const heat=Buffer.alloc(w*h*3),overlay=Buffer.alloc(w*h*3);
 for(let p=0;p<w*h;p++){
  const i=p*4,j=p*3,e=err(i);
  for(let k=0;k<3;k++){
   const av=(a.data[i+k]*a.data[i+3]+255*(255-a.data[i+3]))/255,bv=(b.data[i+k]*b.data[i+3]+255*(255-b.data[i+3]))/255;
   overlay[j+k]=Math.round((av+bv)/2);
  }
  heat[j]=mask[p]?0:Math.min(255,Math.ceil(e*4));heat[j+2]=mask[p]?255:0;
 }
 const status=regions.some(r=>r.status==='FAIL')?'FAIL':'PASS';
 const report={status,scope:'declared_ROI_numeric_gate_only',overallUiAcceptance:'NOT_RUN',snapshotId:c.snapshotId,comparisonType:c.comparisonType,
  baselineHash:hash(bb),actualHash:hash(ab),configHash:hash(fs.readFileSync(config)),
  alignment:{...al,baselineScale:+scale.toFixed(5),originalSizes:original,comparedSize:[w,h]},
  iccConverted:{baseline:a.iccConverted,actual:b.iccConverted},
  maskedFraction:masked/(w*h),regions,bands,sharpVersion:sharp.versions.sharp};
 fs.mkdirSync(outdir);
 const rgb=async(buf)=>sharp(buf,{raw:{width:w,height:h,channels:3}});
 const flat=async(img)=>sharp(img.data,{raw:{width:w,height:h,channels:4}}).flatten({background:'#ffffff'}).png().toBuffer();
 const gap=16,side=await sharp({create:{width:w*3+gap*2,height:h,channels:3,background:'#808080'}}).composite([
  {input:await flat(a),left:0,top:0},{input:await flat(b),left:w+gap,top:0},{input:await (await rgb(heat)).png().toBuffer(),left:2*(w+gap),top:0}]).png().toBuffer();
 atomicNew(path.join(outdir,'report.json'),JSON.stringify(report,null,2));
 atomicNew(path.join(outdir,'overlay.png'),await (await rgb(overlay)).png().toBuffer());
 atomicNew(path.join(outdir,'heatmap.png'),await (await rgb(heat)).png().toBuffer());
 atomicNew(path.join(outdir,'side-by-side.png'),side);
 console.log(JSON.stringify(report,null,2));process.exitCode=status==='PASS'?0:1;
})().catch(fail);
