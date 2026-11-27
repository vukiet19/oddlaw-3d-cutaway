const path = require('node:path');
const fs = require('node:fs');
const fromRuntime = require('node:module').createRequire(path.join(process.env.NODE_PATH,'..','package.json'));
const {bundle} = fromRuntime('@remotion/bundler');
const {renderFrames, openBrowser, selectComposition} = fromRuntime('@remotion/renderer');

async function main() {
  const [publicDir, output, executable] = process.argv.slice(2);
  const {width,height,fps,frames} = JSON.parse(fs.readFileSync(path.join(publicDir,'compiled.json'),'utf8'));
  const modules = process.env.NODE_PATH;
  const serveUrl = await bundle({
    entryPoint:path.join(__dirname,'stage.jsx'), publicDir,
    outDir:path.join(path.dirname(publicDir),'bundle'), rootDir:path.dirname(modules),
    enableCaching:false, webpackOverride:config => ({
      ...config,resolve:{...config.resolve,modules:[modules,...(config.resolve?.modules ?? ['node_modules'])]},
    })
  });
  const chromiumOptions = {gl:'angle'};
  const browser = await openBrowser('chrome',{browserExecutable:executable,chromiumOptions});
  try {
    const shared = {serveUrl, inputProps:{width,height,fps,frames}, puppeteerInstance:browser, chromiumOptions,
      browserExecutable:executable, timeoutInMilliseconds:120000};
    const composition = await selectComposition({...shared,id:'OddLawShot'});
    await renderFrames({...shared,composition,imageFormat:'png',concurrency:1,outputDir:null,
      onStart:()=>{},onFrameUpdate:()=>{},
      onFrameBuffer:async (frame,i) => fs.promises.writeFile(path.join(output,'frame_'+String(i).padStart(6,'0')+'.png'),frame,{flag:'wx'})
    });
  } finally {await browser.close({silent:true});}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
