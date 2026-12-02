#!/usr/bin/env node
'use strict';
const {fs,path,json,hash,assert,finite,atomicNew,fail,sharpLib,raster}=require('./image_common.cjs');
(async()=>{
 const [config]=process.argv.slice(2);assert(config,'usage: node convert_webp.cjs config.json');
 const c=json(config),sharp=sharpLib();
 assert(typeof c.input==='string'&&typeof c.output==='string','input/output required');
 const input=path.resolve(c.input),out=path.resolve(c.output);
 assert(input!==out&&!fs.existsSync(out),'output must be a new file');
 assert(/\.webp$/i.test(out),'output extension must be webp');
 assert(!/\.9\.png$/i.test(input),'9-patch must not be converted');
 assert(c.mode==='lossless'||c.mode==='lossy','mode must be explicit');
 assert(typeof c.dryRun==='boolean','dryRun must be explicit');
 assert(Number.isInteger(c.minSdk)&&c.minSdk>0,'minSdk required');
 if(c.mode==='lossy'){
  assert(Number.isInteger(c.quality)&&c.quality>=1&&c.quality<=100,'quality must be 1..100');
  assert(finite(c.maxCompositeError)&&c.maxCompositeError>=0&&c.maxCompositeError<=255,'maxCompositeError must be 0..255');
 }
 const bytes=fs.readFileSync(input),src=await raster(sharp,bytes);
 assert(['png','jpeg','webp'].includes(src.meta.format),'only static png/jpeg/webp conversion supported');
 assert(c.minSdk>=((src.meta.hasAlpha||c.mode==='lossless')?18:14),'minSdk incompatible with selected WebP mode/alpha');
 const options={lossless:c.mode==='lossless',quality:c.quality||100,alphaQuality:100,effort:6,exact:true};
 const candidate=await sharp(bytes).webp(options).toBuffer();
 const dst=await raster(sharp,candidate);
 assert(src.info.width===dst.info.width&&src.info.height===dst.info.height,'unexpected dimension change');
 let maxCompositeError=0,alphaError=0,rgbaError=0;
 for(let i=0;i<src.data.length;i+=4){
  const a=src.data[i+3],b=dst.data[i+3];alphaError=Math.max(alphaError,Math.abs(a-b));
  for(let j=0;j<4;j++)rgbaError=Math.max(rgbaError,Math.abs(src.data[i+j]-dst.data[i+j]));
  for(const bg of [0,255])for(let j=0;j<3;j++){
   const av=(src.data[i+j]*a+bg*(255-a))/255,bv=(dst.data[i+j]*b+bg*(255-b))/255;
   maxCompositeError=Math.max(maxCompositeError,Math.abs(av-bv));
  }
 }
 const pass=c.mode==='lossless'?rgbaError===0:alphaError===0&&maxCompositeError<=c.maxCompositeError;
 const smaller=candidate.length<bytes.length;
 const r={status:pass?'PASS':'FAIL',scope:'conversion_candidate_only',inputHash:hash(bytes),candidateHash:hash(candidate),
  inputBytes:bytes.length,candidateBytes:candidate.length,mode:c.mode,options,minSdk:c.minSdk,
  widthPx:src.info.width,heightPx:src.info.height,alphaError,rgbaError,maxCompositeError,
  selected:pass&&smaller,written:false,decision:!pass?'reject_quality':!smaller?'keep_original_larger_or_equal':c.dryRun?'dry_run_candidate':'candidate_written',
  visualReview:'NOT_RUN',sharpVersion:sharp.versions.sharp};
 if(pass&&smaller&&!c.dryRun){atomicNew(out,candidate);r.written=true;r.output=out;}
 console.log(JSON.stringify(r,null,2));process.exitCode=pass?0:1;
})().catch(fail);
