// Keep browser speech and server audio separate. Both paths return an editable draft.
const locales = {en:"en-IN",hi:"hi-IN",te:"te-IN"};
let recognizer, recorder, playing, timer, generation=0, pending=false;

export function stopAudio(){
  generation++;
  window.speechSynthesis?.cancel();
  if(playing){ playing.pause(); URL.revokeObjectURL(playing.src); playing=null; }
}

export async function read(text, lang, server, api, notice) {
  stopAudio();
  const id=generation;
  if(server){
    const blob=await api("/speech",{text:text.slice(0,3000)});
    if(id!==generation)return;
    playing=new Audio(URL.createObjectURL(blob));
    playing.onended=stopAudio;
    await playing.play();
    return;
  }
  if(!window.speechSynthesis) return notice("Speech playback is unavailable in this browser.");
  const speech=new SpeechSynthesisUtterance(text);
  speech.lang=locales[lang];
  const voices=speechSynthesis.getVoices();
  const voice=voices.find(v=>v.lang===speech.lang)||voices.find(v=>v.lang.startsWith(lang));
  if(voice) speech.voice=voice;
  else if(voices.length && lang!=="en")return notice("Install a voice for this language or enable server speech.");
  speech.onerror=e=>{if(!["canceled","interrupted"].includes(e.error))notice("The selected voice is unavailable.");};
  speechSynthesis.speak(speech);
}

export function cancelInput(){
  clearTimeout(timer);
  recognizer?.abort();
  if(recorder){
    recorder.onstop=null;
    recorder.stream.getTracks().forEach(t=>t.stop());
    recorder=null;
  }
}

export async function listen(lang, server, api, status, draft, notice){
  stopAudio();
  if(pending)return;
  if(recognizer){recognizer.stop();return;}
  if(recorder){if(recorder.state!=="inactive")recorder.stop();return;}
  if(!server){
    const Speech=window.SpeechRecognition||window.webkitSpeechRecognition;
    if(!Speech)return notice("Use a browser with speech recognition, enable server audio or type your message.");
    const r=recognizer=new Speech();
    r.lang=locales[lang]||"en-IN";
    r.interimResults=false; r.continuous=false;
    r.onstart=()=>status(true);
    r.onresult=e=>draft(e.results[0][0].transcript);
    r.onerror=e=>{if(e.error!=="aborted")notice("Microphone: "+e.error+". Check permissions and language.");};
    r.onend=()=>{recognizer=null;status(false);};
    try{ r.start(); }catch{recognizer=null;status(false);notice("Cannot start voice input.");}
    return;
  }
  pending=true;
  let stream;
  try{
    stream=await navigator.mediaDevices.getUserMedia({audio:true});
    const type=["audio/webm","audio/ogg","audio/mp4"].find(x=>MediaRecorder.isTypeSupported(x));
    if(!type)throw new Error("Recording format unavailable.");
    const parts=[];
    recorder=new MediaRecorder(stream,{mimeType:type});
    recorder.ondataavailable=e=>parts.push(e.data);
    recorder.onstop=async()=>{
      clearTimeout(timer);stream.getTracks().forEach(t=>t.stop());
      recorder=null;status(false);
      const data=new FormData();
      data.append("file",new Blob(parts,{type}),"clip."+type.split("/")[1]);
      pending=true;
      try{
        notice("Transcribing…");
        const result=await api("/transcribe?lang="+lang,data);
        draft(result.text);
      }catch(error){notice(error.message);}
      finally{pending=false;}
    };
    recorder.start();status(true);
    timer=setTimeout(()=>{if(recorder?.state==="recording")recorder.stop();},60000);
  }catch(error){
    stream?.getTracks().forEach(t=>t.stop());recorder=null;
    notice(error.message||"Unable to open the microphone.");
  }finally{pending=false;}
}
