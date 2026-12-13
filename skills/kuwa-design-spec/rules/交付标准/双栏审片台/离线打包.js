// Store entries without transcoding. Read one chunk at a time for CRC.
async function buildZip(entries,progress){
  const table=new Uint32Array(256);
  for(let i=0;i<256;i++){let n=i;for(let j=0;j<8;j++)n=n&1?0xedb88320^(n>>>1):n>>>1;table[i]=n}
  async function crc(blob){let n=-1;for(let offset=0;offset<blob.size;offset+=4194304){const bytes=new Uint8Array(await blob.slice(offset,offset+4194304).arrayBuffer());for(const v of bytes)n=table[(n^v)&255]^(n>>>8)}return (n^-1)>>>0}
  function header(size){const bytes=new Uint8Array(size),v=new DataView(bytes.buffer);return {bytes,u16:(p,n)=>v.setUint16(p,n,true),u32:(p,n)=>v.setUint32(p,n,true),u64:(p,n)=>v.setBigUint64(p,BigInt(n),true)}}
  function extra(values){if(!values.length)return new Uint8Array();const h=header(4+8*values.length);h.u16(0,1);h.u16(2,8*values.length);values.forEach((v,i)=>h.u64(4+i*8,v));return h.bytes}
  const files=[],directory=[],encoder=new TextEncoder(),max=0xffffffff;
  let pos=0,centralSize=0,large=false;
  for(const [i,[name,blob]] of entries.entries()){
    progress(i+1,entries.length);const path=encoder.encode(name),sum=await crc(blob),big=blob.size>=max,far=pos>=max,vs=big||far?45:20;
    large=large||big||far;
    const sz=big?max:blob.size,localExtra=extra(big?[blob.size,blob.size]:[]),centralExtra=extra([...(big?[blob.size,blob.size]:[]),...(far?[pos]:[])]);
    const l=header(30);l.u32(0,0x04034b50);l.u16(4,vs);l.u16(6,2048);l.u16(12,33);l.u32(14,sum);l.u32(18,sz);l.u32(22,sz);l.u16(26,path.length);l.u16(28,localExtra.length);
    const c=header(46);c.u32(0,0x02014b50);c.u16(4,vs);c.u16(6,vs);c.u16(8,2048);c.u16(14,33);c.u32(16,sum);c.u32(20,sz);c.u32(24,sz);c.u16(28,path.length);c.u16(30,centralExtra.length);c.u32(42,far?max:pos);
    files.push(l.bytes,path,localExtra,blob);directory.push(c.bytes,path,centralExtra);centralSize+=46+path.length+centralExtra.length;pos+=30+path.length+localExtra.length+blob.size;
  }
  const count=entries.length;large=large||pos>=max||centralSize>=max||count>=65535;
  if(large){const z=header(56);z.u32(0,0x06064b50);z.u64(4,44);z.u16(12,45);z.u16(14,45);z.u64(24,count);z.u64(32,count);z.u64(40,centralSize);z.u64(48,pos);
    const loc=header(20);loc.u32(0,0x07064b50);loc.u64(8,pos+centralSize);loc.u32(16,1);directory.push(z.bytes,loc.bytes)}
  const end=header(22);end.u32(0,0x06054b50);end.u16(8,Math.min(count,65535));end.u16(10,Math.min(count,65535));end.u32(12,Math.min(centralSize,max));end.u32(16,Math.min(pos,max));
  return new Blob([...files,...directory,end.bytes],{type:'application/zip'});
}
