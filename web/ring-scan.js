'use strict';
// A long horizontal run, using regular snapshots for random access.
// The worker receives only the initial row. No commands or expected answer.
function ringSweep(row,h){
  const left=ringSweep.left,right=ringSweep.right;
  let count=0;
  for(let j=1-(h&1);j<row.length-1;j+=2){
    const k=3*row[j]+row[j+1];
    if(k){
      const a=left[k],b=right[k];
      row[j]=a;row[j+1]=b;count+=(a!==0)+(b!==0);
    }
  }
  return count;
}
ringSweep.left=[0,1,0,0,0,2,2,0,1];
ringSweep.right=[0,0,1,1,2,2,2,0,0];

function scanRingRow(seed){
  if(typeof seed!=='string'||!/^[01]+$/.test(seed)||seed.length%2||seed.length>17400)
    throw Error('Для запуска нужна двоичная строка чётной длины.');
  const L=seed.length,width=L+2,stride=64;
  const row=new Uint8Array(width),counts=new Uint16Array(L+1),exits=[];
  const samples=new Uint8Array(width*(1+Math.floor(L/stride)));
  const w=Math.min(1150,width),n=Math.min(720,L+1),marks=new Uint8Array(w*n);
  const xmap=Uint16Array.from(row,(_,j)=>Math.floor(j*w/width));
  for(let j=0;j<L;j++){
    row[j+1]=+seed[j];counts[0]+=row[j+1];
  }
  for(let h=0;h<=L;h++){
    if(h){
      counts[h]=ringSweep(row,h-1)-row[0];
      if(row[L+1]||row[0]>1)throw Error('Клетки за пределами расчёта.');
      if(row[0]){
        exits.push(h);
        if(h!==L)throw Error('До чтения обнаружен ранний выход.');
      }
    }
    if(h%stride===0)samples.set(row,width*h/stride);
    const top=Math.floor(h*n/(L+1))*w;
    for(let j=0;j<width;j++)if(row[j])marks[top+xmap[j]]|=row[j];
  }
  if(counts[L])throw Error('На ленте остались занятые клетки.');
  return {L,w,n,stride,marks,samples,counts,exits};
}

if(typeof WorkerGlobalScope!=='undefined'&&self instanceof WorkerGlobalScope){
  self.onmessage=e=>{
    try{
      const data=scanRingRow(e.data);
      self.postMessage(data,[data.marks.buffer,data.samples.buffer,data.counts.buffer]);
    }catch(error){self.postMessage({error:error.message})}
  };
}

function loadRingFrames(data){
  const {L,w,n,stride,marks,samples,counts,exits}=data;
  const buffer=document.createElement('canvas'),width=L+2;
  buffer.width=w;buffer.height=n;
  const ctx=buffer.getContext('2d'),img=ctx.createImageData(w,n);
  const palette=[[0,0,0],[83,224,191],[255,172,100],[236,228,255]];
  for(let i=0;i<marks.length;i++){
    const a=marks[i];
    if(!a)continue;
    const c=palette[a],j=4*i;
    img.data[j]=c[0];img.data[j+1]=c[1];img.data[j+2]=c[2];img.data[j+3]=255;
  }
  ctx.putImageData(img,0,0);
  let frame=-1;
  const row=new Uint8Array(width);
  function at(h,x){
    if(x< -1||x>L)return 0;
    if(h!==frame){
      const j=Math.floor(h/stride),start=j*stride;
      if(frame<start||frame>h){
        row.set(samples.subarray(j*width,(j+1)*width));frame=start;
      }
      while(frame<h)ringSweep(row,frame++);
    }
    return row[x+1];
  }
  return {at,exits,counts,buffer,L};
}
