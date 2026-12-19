// Run with Node 22.12+ using node --test tests/voice.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import {listen,read,stopAudio} from "../aura/static/voice.js";

test("Telugu dictation returns an editable transcript, no network action",async()=>{
  const states=[];
  let result="";
  globalThis.window={SpeechRecognition:class {
    start(){
      assert.equal(this.lang,"te-IN"); this.onstart();
      this.onresult({results:[[{transcript:"నా లక్ష్యం"}]]});this.onend();
    }
  }};
  await listen("te",false,assert.fail,x=>states.push(x),text=>result=text,assert.fail);
  assert.equal(result,"నా లక్ష్యం");assert.deepEqual(states,[true,false]);
});

test("Missing browser support shows a useful message",async()=>{
  globalThis.window={};let message;
  await listen("en",false,assert.fail,assert.fail,assert.fail,x=>message=x);
  assert.match(message,/type your message/);
});

test("Hindi playback selects the device voice and can be stopped",async()=>{
  let spoken,cancelled=0;
  globalThis.SpeechSynthesisUtterance=class {constructor(t){this.text=t;}};
  globalThis.speechSynthesis={getVoices:()=>[{lang:"hi-IN"}],speak:x=>spoken=x,cancel:()=>cancelled++};
  globalThis.window={speechSynthesis};
  await read("नमस्ते","hi",false,assert.fail,assert.fail);
  assert.equal(spoken.voice.lang,"hi-IN");assert.equal(spoken.text,"नमस्ते");
  stopAudio();assert.ok(cancelled>=2);
});
