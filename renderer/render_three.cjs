const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const crypto = require('node:crypto');
const readline = require('node:readline');
const {performance} = require('node:perf_hooks');
const modules = process.env.NODE_PATH;
const fromRuntime = require('node:module').createRequire(path.join(modules, '..', 'package.json'));
const {bundle} = fromRuntime('@remotion/bundler');
const {renderFrames, openBrowser, selectComposition} = fromRuntime('@remotion/renderer');

const seconds = since => +(Math.max(0, performance.now() - since) / 1000).toFixed(3);
const hash = buffer => crypto.createHash('sha256').update(buffer).digest('hex');
function bundleKey() {
  const inputs = fs.readdirSync(__dirname)
    .filter(name => /\.(jsx|js|mjs|cjs|css|json)$/.test(name)).sort()
    .map(name => [name, hash(fs.readFileSync(path.join(__dirname, name)))]);
  const lock = path.join(modules, '.package-lock.json');
  inputs.push(['runtime', process.version, process.platform, process.arch, modules,
    fs.existsSync(lock) ? hash(fs.readFileSync(lock)) : null]);
  return hash(JSON.stringify(inputs));
}

function inventory(dir, prefix = '') {
  const files = {};
  for (const ent of fs.readdirSync(path.join(dir, prefix), {withFileTypes:true})) {
    const name = path.join(prefix,ent.name);
    if (ent.isDirectory()) Object.assign(files,inventory(dir,name));
    else if (ent.isFile()) files[name] = hash(fs.readFileSync(path.join(dir,name)));
    else throw new Error('Unexpected cached bundle entry ' + name);
  }
  return files;
}

function validStatic(cache) {
  const expected = JSON.parse(fs.readFileSync(path.join(cache,'files.json'),'utf8'));
  if (!expected['index.html']) return false;
  return JSON.stringify(inventory(path.join(cache,'static'))) === JSON.stringify(expected);
}
function readCached(cache, destination) {
  try {
    if (!validStatic(cache)) return false;
    fs.cpSync(path.join(cache,'static'), destination, {recursive:true});
    return true;
  } catch (err) {
    if (err.code !== 'ENOENT') console.error('Bundle cache unavailable:',err.message);
    return false;
  }
}

async function prepareBundle(work, cacheRoot) {
  const destination = path.join(work,'bundle');
  const cache = path.join(cacheRoot,bundleKey());
  if (readCached(cache,destination)) return {destination,cacheHit:true};
  // Empty dedicated public folder. Each shot is staged into the private run copy.
  const emptyPublic = path.join(work,'empty-public');
  fs.mkdirSync(emptyPublic,{recursive:true});
  await bundle({entryPoint:path.join(__dirname,'stage.jsx'),publicDir:emptyPublic,outDir:destination,
    rootDir:path.dirname(modules),enableCaching:false,
    webpackOverride:config => ({...config,resolve:{...config.resolve,modules:[modules,...(config.resolve?.modules ?? ['node_modules'])]}})});
  let pending;
  try {
    fs.mkdirSync(cacheRoot,{recursive:true});
    pending = fs.mkdtempSync(path.join(cacheRoot,'.building-'));
    const staticDir = path.join(pending,'static');
    fs.cpSync(destination,staticDir,{recursive:true});
    fs.writeFileSync(path.join(pending,'files.json'),JSON.stringify(inventory(staticDir)));
    if (fs.existsSync(cache)) {
      let valid = false;
      try {valid = validStatic(cache);} catch { /* Missing or damaged cache metadata. */ }
      if (valid) return {destination,cacheHit:false};
      // Evict only this verified content-addressed entry, never the cache root.
      const quarantine = path.join(cacheRoot,'.invalid-'+crypto.randomUUID());
      fs.renameSync(cache,quarantine);
      fs.rmSync(quarantine,{recursive:true,force:true});
    }
    fs.renameSync(pending,cache);
  } catch (err) {
    // A concurrent producer can win the atomic rename. Our private build is ready.
    if (!fs.existsSync(cache)) console.error('Could not save reusable bundle:',err.message);
  } finally {
    if (pending) fs.rmSync(pending,{recursive:true,force:true});
  }
  return {destination,cacheHit:false};
}

async function runSession(work, executable, concurrency) {
  const cacheRoot = path.resolve(process.env.ODDLAW_BUNDLE_CACHE ||
    path.join(os.tmpdir(),'oddlaw-remotion-bundles'));
  const report = value => process.stdout.write('ODDLAW ' + JSON.stringify(value) + '\n');
  const start = performance.now();
  const {destination,cacheHit} = await prepareBundle(work,cacheRoot);
  const bundleSeconds = seconds(start);
  const chromiumOptions = {gl:'angle'};
  const launch = performance.now();
  const browser = await openBrowser('chrome',{browserExecutable:executable,chromiumOptions,logLevel:'error'});
  report({ready:true,bundle_cache_hit:cacheHit,bundle_seconds:bundleSeconds,browser_seconds:seconds(launch)});
  const stream = readline.createInterface({input:process.stdin,crlfDelay:Infinity});
  try {
    for await (const line of stream) {
      const {publicDir,output,width,height,fps,frames} = JSON.parse(line);
      const shotName = 'shot-'+crypto.randomUUID();
      const staged = path.join(destination,'public',shotName);
      try {
        // Session and compiler temp directories reside on the same volume.
        fs.mkdirSync(path.dirname(staged),{recursive:true});
        fs.renameSync(publicDir,staged);
        const inputProps = {width,height,fps,frames,shotDir:shotName+'/'};
        const shared = {serveUrl:destination,inputProps,puppeteerInstance:browser,chromiumOptions,
          browserExecutable:executable,timeoutInMilliseconds:120000,logLevel:'error'};
        const t = performance.now();
        const composition = await selectComposition({...shared,id:'OddLawShot'});
        const decode = performance.now();
        await renderFrames({...shared,composition,imageFormat:'png',concurrency:Math.min(concurrency,frames),
          outputDir:null,onStart:()=>{},onFrameUpdate:()=>{},
          onFrameBuffer:(buffer,i)=>fs.promises.writeFile(path.join(output,'frame_'+String(i).padStart(6,'0')+'.png'),buffer,{flag:'wx'})});
        report({ok:true,select_seconds:+((decode-t)/1000).toFixed(3),frames_seconds:seconds(decode),
          concurrency:Math.min(concurrency,frames)});
      } catch (err) {
        report({ok:false,error:String(err.stack || err)});
        break;
      } finally {
        fs.rmSync(staged,{recursive:true,force:true});
      }
    }
  } finally {
    stream.close();
    await browser.close({silent:true});
  }
}

const [work,executable,parallel] = process.argv.slice(2);
const concurrency = Number(parallel);
if (!Number.isInteger(concurrency) || concurrency<1 || concurrency>4) {
  throw new Error('ODDLAW_THREE_CONCURRENCY must be between 1 and 4');
}
runSession(work,executable,concurrency).catch(err=>{console.error(err);process.exitCode=1;});
