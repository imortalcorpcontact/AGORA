import { useEffect, useRef, useState } from "react";

const API=import.meta.env.VITE_API_URL??window.location.origin;
async function api<T>(path:string,token:string,init?:RequestInit):Promise<T>{
 const response=await fetch(`${API}/api/v1${path}`,{...init,headers:{...(init?.body&&!(init.body instanceof FormData)?{"Content-Type":"application/json"}:{}),Authorization:`Bearer ${token}`,...init?.headers}});
 const result=await response.json().catch(()=>({}));if(!response.ok)throw new Error(result.detail??"Action impossible.");return result as T;
}
export function VoiceRoomControl({token,roomId}:{token:string;roomId:string}){
 const [connected,setConnected]=useState(false);const [error,setError]=useState("");
 const socket=useRef<WebSocket|null>(null);const local=useRef<MediaStream|null>(null);
 const peers=useRef<Map<string,RTCPeerConnection>>(new Map());const audioRefs=useRef<Map<string,HTMLAudioElement>>(new Map());
 function cleanup(closeSocket:boolean){
  const current=socket.current;socket.current=null;
  if(current&&closeSocket){if(current.readyState===WebSocket.OPEN)current.send(JSON.stringify({type:"leave"}));if(current.readyState<WebSocket.CLOSING)current.close();}
  local.current?.getTracks().forEach(track=>track.stop());local.current=null;
  peers.current.forEach(peer=>peer.close());peers.current.clear();
  audioRefs.current.forEach(audio=>{audio.pause();audio.srcObject=null;});audioRefs.current.clear();setConnected(false);
 }
 async function connect(){
  setError("");
  try{
   const ticket=await api<{ticket:string}>("/realtime/ticket",token,{method:"POST"});
   const ice=await api<{ice_servers:RTCIceServer[]}>("/voice/ice-config",token);
   const stream=await navigator.mediaDevices.getUserMedia({audio:true,video:false});local.current=stream;
   const wsBase=API.replace(/^http/,"ws");const ws=new WebSocket(`${wsBase}/api/v1/realtime/voice/${roomId}?ticket=${encodeURIComponent(ticket.ticket)}`);socket.current=ws;
   const send=(data:unknown)=>{if(ws.readyState===WebSocket.OPEN)ws.send(JSON.stringify(data));};
   const peer=(id:string)=>{let pc=peers.current.get(id);if(pc)return pc;pc=new RTCPeerConnection({iceServers:ice.ice_servers});stream.getTracks().forEach(track=>pc!.addTrack(track,stream));pc.onicecandidate=e=>{if(e.candidate)send({type:"ice",data:{to:id,candidate:e.candidate}});};pc.ontrack=e=>{let audio=audioRefs.current.get(id);if(!audio){audio=new Audio();audio.autoplay=true;audioRefs.current.set(id,audio);}audio.srcObject=e.streams[0];};peers.current.set(id,pc);return pc;};
   ws.onmessage=async event=>{const msg=JSON.parse(event.data) as {type:string;peer_id?:string;data?:any};if(!msg.peer_id)return;
    if(msg.type==="offer"){const pc=peer(msg.peer_id);await pc.setRemoteDescription(msg.data);const answer=await pc.createAnswer();await pc.setLocalDescription(answer);send({type:"answer",data:{to:msg.peer_id,...answer}});}
    if(msg.type==="answer"){const pc=peers.current.get(msg.peer_id);if(pc)await pc.setRemoteDescription(msg.data);}
    if(msg.type==="ice"){const pc=peers.current.get(msg.peer_id);if(pc&&msg.data?.candidate)await pc.addIceCandidate(msg.data.candidate);}
    if(msg.type==="peer_joined"){const pc=peer(msg.peer_id);const offer=await pc.createOffer();await pc.setLocalDescription(offer);send({type:"offer",data:{to:msg.peer_id,...offer}});}
    if(msg.type==="peer_left"){peers.current.get(msg.peer_id)?.close();peers.current.delete(msg.peer_id);const audio=audioRefs.current.get(msg.peer_id);if(audio){audio.pause();audio.srcObject=null;audioRefs.current.delete(msg.peer_id);}}
   };
   ws.onopen=()=>setConnected(true);ws.onerror=()=>setError("Connexion vocale impossible.");ws.onclose=()=>{if(socket.current===ws)cleanup(false);};
  }catch(cause){cleanup(false);setError(cause instanceof Error?cause.message:"Microphone indisponible.");}
 }
 useEffect(()=>()=>cleanup(true),[]);
 return <div className="voice-room-control"><div><strong>Salon vocal</strong><small>{connected?"Connecté · microphone actif":"Audio en direct"}</small></div>{connected?<button onClick={()=>cleanup(true)}>Quitter le vocal</button>:<button onClick={()=>void connect()}>Rejoindre le vocal</button>}{error&&<small className="form-error">{error}</small>}</div>;
}
