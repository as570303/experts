'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const LIMIT=80000000;
function sharpLib(){
 const candidates=[process.env.ANDROID_UI_SHARP_MODULE,'sharp',path.join(__dirname,'..','node_modules','sharp')].filter(Boolean);
 for(const c of candidates){try{return require(c);}catch{}}
 throw Error('sharp dependency unavailable; run `npm ci` in '+path.join(__dirname,'..')+' or set ANDROID_UI_SHARP_MODULE');
}
function json(p){return JSON.parse(fs.readFileSync(p,'utf8'));}
function hash(b){return crypto.createHash('sha256').update(b).digest('hex');}
function assert(ok,msg){if(!ok)throw Error(msg);}
function finite(x){return typeof x==='number'&&Number.isFinite(x);}
function atomicNew(p,data){
 const temp=p+'.tmp-'+crypto.randomUUID();
 // linkSync never overwrites an existing file; fall back to an existence check where hard links are unsupported.
 try{fs.writeFileSync(temp,data,{flag:'wx'});
  try{fs.linkSync(temp,p);}catch(e){if(!['EPERM','ENOTSUP','EXDEV','EOPNOTSUPP'].includes(e.code))throw e;assert(!fs.existsSync(p),'output already exists: '+p);fs.renameSync(temp,p);}
 }finally{if(fs.existsSync(temp))fs.unlinkSync(temp);}
}
function safe(root,rel){assert(typeof rel==='string'&&rel&&!path.isAbsolute(rel),'path must be relative');
 const base=fs.realpathSync(root),p=fs.realpathSync(path.resolve(base,rel));
 assert(p.startsWith(base+path.sep),'asset path escapes project root');return p;}
function fail(e){console.log(JSON.stringify({status:'BLOCKED',error:e.message}));process.exitCode=2;}
// Decode a static image to RGBA. Strict mode (default) refuses ICC/non-sRGB input so asset conversion never
// silently changes colours. allowIcc=true converts through the embedded profile to sRGB and records it.
async function raster(sharp,input,opts={}){
 const m=await sharp(input,{failOn:'error',limitInputPixels:LIMIT}).metadata();
 assert((m.pages||1)===1,'animated/multipage images need separate workflow');
 assert(!m.orientation||m.orientation===1,'normalize orientation explicitly before processing');
 if(!opts.allowIcc)assert(m.space==='srgb'&&!m.icc,'explicit sRGB normalization required; embedded ICC is not inferred');
 let img=sharp(input,{failOn:'error',limitInputPixels:LIMIT});
 if(opts.allowIcc)img=img.toColourspace('srgb');
 const r=await img.ensureAlpha().raw().toBuffer({resolveWithObject:true});
 assert(r.info.channels===4,'expected RGBA');
 return {meta:m,iccConverted:!!(opts.allowIcc&&(m.icc||m.space!=='srgb')),...r};
}
module.exports={fs,path,json,hash,assert,finite,atomicNew,safe,fail,sharpLib,raster,LIMIT};
