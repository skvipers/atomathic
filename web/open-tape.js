'use strict';
// A separate horizontal simulator. No stage transitions or final answer
// enter the evolution. A unit to the left of x=0 keeps moving left through
// vacuum. Record it when it first crosses x=-1 and stop storing its tail.
function openTape(seed){
  if(!/^[012]+$/.test(seed)||seed.length%2||seed.length>4000)throw Error('Проверьте длину и алфавит строки.');
  const L=seed.length,width=L+2;
  const left=[0,1,0,0,0,2,2,0,1],right=[0,0,1,1,2,2,2,0,0];
  const cells=new Uint8Array(width*(L+1)),counts=new Uint16Array(L+1);
  const exits=[];
  for(let x=0;x<L;x++){
    cells[x+1]=+seed[x];
    if(cells[x+1])counts[0]++;
  }
  for(let h=0;h<L;h++){
    const a=width*h,b=a+width;
    let count=0;
    for(let j=1-(h&1);j<=L;j+=2){
      const k=3*cells[a+j]+cells[a+j+1];
      if(!k)continue;
      cells[b+j]=left[k];cells[b+j+1]=right[k];
      count+=Number(!!left[k])+Number(!!right[k]);
    }
    if(cells[b+L+1]||cells[b]>1)throw Error('Сигнал достиг дальней границы расчёта.');
    if(cells[b])exits.push(h+1);
    counts[h+1]=count-cells[b];
  }
  function at(h,x){
    if(x>=-1&&x<=L)return cells[h*width+x+1];
    if(x<-1&&x+h+1>=0)return cells[(x+h+1)*width];
    return 0;
  }
  // Aggregate into display pixels so thin paths never disappear at low zoom.
  const buffer=document.createElement('canvas');
  const w=buffer.width=Math.min(width,1150),n=buffer.height=Math.min(L+1,720);
  const ctx=buffer.getContext('2d'),img=ctx.createImageData(w,n);
  const palette=[[0,0,0],[83,224,191],[255,172,100],[236,228,255]];
  const marks=new Uint8Array(w*n);
  for(let h=0;h<=L;h++){
    const v=Math.floor(h*n/(L+1))*w;
    for(let i=0;i<width;i++){
      const c=cells[h*width+i];
      if(c)marks[v+Math.floor(i*w/width)]|=c;
    }
  }
  for(let i=0;i<marks.length;i++){
    const a=marks[i];
    if(!a)continue;
    const c=palette[a];
    img.data[4*i]=c[0];img.data[4*i+1]=c[1];img.data[4*i+2]=c[2];img.data[4*i+3]=255;
  }
  ctx.putImageData(img,0,0);
  return {at,exits,counts,buffer,L};
}

function drawOpenTape(raw,h,focus,tools){
  const {canvas,label,line,dot,box}=tools;
  const {W,H,ctx}=canvas(),small=W<500,L=raw.L;
  const l=small?11:22,r=W-l,top=39,bottom=H-93,sw=r-l,sh=bottom-top;
  const x=i=>l+sw*(i+1.5)/(L+2),y=i=>top+sh*(i+.5)/(L+1);
  const len=small?21:37,dx=sw/len;
  const start=Math.max(-1,Math.min(L-len+1,focus-Math.floor(len/2)));
  label('h = '+h,l,24,4,'left',13,true);
  label('Занято внутри   '+raw.counts[h],r,24,1,'right',12,true);
  ctx.save();ctx.imageSmoothingEnabled=false;
  box(l,top,sw,sh,'#141d34',0);
  ctx.globalAlpha=.22;ctx.drawImage(raw.buffer,l,top,sw,sh);
  ctx.beginPath();ctx.rect(l,top,sw,Math.max(1,sh*(h+1)/(L+1)));ctx.clip();
  ctx.globalAlpha=1;ctx.drawImage(raw.buffer,l,top,sw,sh);ctx.restore();
  line(l,y(h),r,y(h),4);
  const mx=x(focus),my=y(h);
  ctx.lineWidth=1.5;ctx.strokeStyle='#c2abff';
  ctx.beginPath();ctx.arc(mx,my,5,0,Math.PI*2);ctx.stroke();
  for(let i=0;i<len;i++){
    const c=raw.at(h,start+i),px=l+dx*(i+.5);
    if(start+i===focus)box(px-dx*.46,H-74,dx*.92,43,'#3c3561',5);
    dot(px,H-53,c?Math.min(dx*.32,7):1.8,c);
    if(c&&dx>17)label(c,px,H-34,4,'center',10);
  }
  label('x = '+start,l,H-12,5,'left',11);
  label('x = '+focus,W/2,H-12,3,'center',12,true);
  label('x = '+(start+len-1),r,H-12,5,'right',11);
  return (px,py)=>{
    if(py<top-4||py>bottom+4)return null;
    return {h:Math.max(0,Math.min(L,Math.floor((py-top)/sh*(L+1)))),
            x:Math.max(-1,Math.min(L,Math.floor((px-l)/sw*(L+2))-1))};
  };
}