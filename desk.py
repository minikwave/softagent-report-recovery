"""Local report viewer. Consume the demo's JSON stream. Optional MP4 is captured from this same framebuffer."""
from PIL import Image,ImageFont,ImageDraw
from pathlib import Path
import argparse,sys,subprocess,json,platform,functools,shutil
TITLE='Report recovery'
TAG='PAID REPORT   /   SYNTHETIC ORDER'
TOTAL=6
ACCENT='#6de1c6'
BG='#0d1929'
LIGHT='#f5f7f8'
MUTED='#a6bbd1'
GREEN='#69e5b0'
GOLD='#ffcc81'
def scenes(stream):
    mode=None; stopped=None; restarted=None; removed=None
    for e in stream:
        k,v=e['event'],e['value']
        if k=='mode':
            if v not in ('LOCAL','ARCHIL'):raise ValueError('unknown source')
            mode='LOCAL REHEARSAL  /  NO CLOUD' if v=='LOCAL' else 'ARCHIL  /  SYNTHETIC RECORDS'
        elif k=='stopped':stopped=v
        elif k=='restarted':restarted=v
        elif k=='removed':removed=v
        elif k=='capture':
            yield ('The report was paid for. The worker quit.',
                   [('Operation','report-17','APPROVED'),('Limit','USD 12.50','FIXTURE'),
                   ('Provider commits',str(v['writes']),'RECORDED'),('Response',v['response'],'LOST')],
                   'DECISION','Do not buy a second copy. Inspect the original evidence.',
                   'A synthetic purchase commits just before the worker exits with code 75.',mode)
        elif k=='recovery':
            if mode.startswith('ARCHIL') and not(stopped and stopped==restarted):raise ValueError('No restart proof')
            area='Archil root disk' if stopped else 'local directory'
            yield ('Start a fresh worker. Keep the receipt.',
                [('Storage',area,'RESTORED'),('Receipt',v['proof'],'MATCH'),
                ('Report SHA-256',v['reportHash'][:24],'MATCH'),('New purchases',str(v['newWrites']),v['status'])],
                'HANDOFF','Check the order, price, age and report bytes before releasing the result.',
                'A separate process reads the original proof and claims the handoff once.',mode)
        elif k=='replay':
            yield ('A retry must not deliver twice.',
               [('Operation',v['operation'],'SAME'),('Decision trace',v['trace'][:20],'SAME'),
               ('Release again',str(v['release']),'BLOCKED'),('New purchases',str(v['newWrites']),'NONE')],
               'REPLAY',v['status'].replace('_',' ')+'   /   return the prior decision.',
               'Another worker sees the existing delivery marker on disk.',mode)
        elif k=='exceptions':
            for j in (0,4):
                yield (['Would a different charge slip through?','A receipt alone cannot prove delivery.'][j//4],
                    [(a['scenario'],','.join(a['failed']),a['status']) for a in v[j:j+4]],'VERIFICATION',
                    'Any failed required check leaves the next step on hold.',
                    'These changes are made to copies in memory. The original record stays intact.',mode)
        elif k=='summary':
            if stopped and stopped!=removed:raise ValueError('Missing sandbox cleanup')
            yield ('One purchase. One verified handoff.',
                 [('Synthetic commits',str(v['commits']),'ONCE'),('Additional purchases',str(v['additionalPurchases']),'NONE'),
                 ('Handoffs',str(v['handoffs']),'ONCE'),('Unsafe variants',str(v['exceptionsHeld'])+' / 8','HELD')],
                 'BOUNDARY','Single order on trusted storage. No real payment or live merchant.',
                 'Archil sandbox removed after verification.' if stopped else 'Local run only. The Archil stop and restart still need a live test.',mode)
@functools.lru_cache(None)
def font(pixels,kind=0):
    for paths in [('segoeui.ttf','segoeuib.ttf','consola.ttf'),
                  ('DejaVuSans.ttf','DejaVuSans-Bold.ttf','DejaVuSansMono.ttf'),
                  ('/System/Library/Fonts/Supplemental/Arial.ttf','/System/Library/Fonts/Supplemental/Arial Bold.ttf','/System/Library/Fonts/Menlo.ttc')]:
        try:return ImageFont.truetype(paths[kind],pixels)
        except OSError:pass
    raise RuntimeError('Install DejaVu fonts or select another local typeface.')
def frame(i,heading,rows,chip,note,caption,mode):
    im=Image.new('RGB',(1280,720),BG);g=ImageDraw.Draw(im)
    def txt(x,y,s,n=24,col=LIGHT,k=0,maxw=1150):
        while g.textlength(s,font=font(n,k))>maxw and n>15:n-=1
        g.text((x,y),s,font=font(n,k),fill=col)
    txt(56,32,'SOFTAGENT     /     '+TITLE.upper(),21,ACCENT,1,700)
    txt(824,34,mode,20,MUTED,2,405)
    txt(54,89,heading,47,LIGHT,1)
    txt(56,162,caption,26,MUTED,0)
    g.rounded_rectangle((54,236,1226,555),radius=18,fill='#15283d')
    txt(84,258,TAG,18,MUTED,1)
    for j,(label,value,state) in enumerate(rows):
        y=308+j*55
        if j:g.line((82,y-9,1195,y-9),fill='#304459')
        txt(84,y,label,22,LIGHT,2,340);txt(451,y,value,22,'#d0dcea',2,493)
        color=GOLD if state in ['HOLD','LOST','STOP','BLOCKED','CHECK'] else GREEN
        txt(971,y,state,21,color,1,235)
    txt(56,585,chip,20,ACCENT,1,195);txt(252,582,note,24,LIGHT,0,963)
    txt(56,652,'STEP  %02d / %02d'%(i,TOTAL),18,MUTED,2)
    for j in range(TOTAL):
        x=249+j*(967//TOTAL)
        g.rounded_rectangle((x,661,x+967//TOTAL-8,668),radius=4,fill=ACCENT if j<i else '#2f455f')
    return im
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path,help='New directory for the evidence panels')
    p.add_argument('--ffmpeg',help='Optional path to a local FFmpeg executable')
    opt=p.parse_args(); opt.output.mkdir(parents=True)
    video=None
    if opt.ffmpeg:
        video=subprocess.Popen([opt.ffmpeg,'-v','error','-f','rawvideo','-pix_fmt','rgb24',
        '-s','1280x720','-r','8','-i','pipe:0','-c:v','libx264','-threads','2','-pix_fmt','yuv420p',
        '-preset','veryfast','-crf','16','-movflags','+faststart',str(opt.output/'demo.mp4')],stdin=subprocess.PIPE)
    try:
        count=0
        for count,s in enumerate(scenes((json.loads(line) for line in sys.stdin if line.strip())),1):
            im=frame(count,*s);im.save(opt.output/('%02d.png'%count))
            print(str(count)+'  '+s[0],flush=True)
            if video:
                b=im.tobytes()
                for _ in range(8*8):video.stdin.write(b)
        if count!=TOTAL:raise ValueError('Incomplete event stream')
    finally:
        if video:
            video.stdin.close()
            if video.wait()!=0:raise RuntimeError('Video encoder failed')
if __name__=='__main__':main()
