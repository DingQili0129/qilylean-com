(() => {
'use strict';
const v=document.getElementById('qilyFlightPilot'), status=document.getElementById('qilyFlightStatus');
if(!v||!status) return;
const fallback='fallback.mp4', master='master.m3u8';
let engine=null, usingFallback=false;
function fallbackOnce(){
 if(usingFallback) return;
 usingFallback=true;
 const at=v.currentTime||0, resume=!v.paused;
 if(engine){engine.destroy();engine=null;}
 status.textContent='1080P｜兼容播放';
 v.src=fallback;
 v.addEventListener('loadedmetadata',()=>{if(at>0)v.currentTime=Math.min(at,v.duration||at);if(resume)v.play().catch(()=>{});},{once:true});
 v.load();
}
if(window.Hls&&window.Hls.isSupported()){
 engine=new Hls({startLevel:0,autoStartLoad:true,maxBufferLength:12,maxMaxBufferLength:24,enableWorker:true});
 engine.on(Hls.Events.MANIFEST_PARSED,()=>{status.textContent='1080P｜自动码率';});
 engine.on(Hls.Events.LEVEL_SWITCHED,(_,d)=>{status.textContent='1080P｜自动-'+(d.level===0?'流畅档':'高清档');});
 engine.on(Hls.Events.ERROR,(_,d)=>{if(d.fatal)fallbackOnce();});
 engine.loadSource(master);
 engine.attachMedia(v);
}else if(v.canPlayType('application/vnd.apple.mpegurl')){
 v.src=master;status.textContent='1080P｜原生自适应播放';
 v.addEventListener('error',fallbackOnce,{once:true});
}else{
 status.textContent='1080P｜兼容播放';
}
})();
