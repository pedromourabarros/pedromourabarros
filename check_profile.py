import io, base64, re
from playwright.sync_api import sync_playwright
from pypdf import PdfReader
from PIL import Image
from pathlib import Path
from urllib.parse import urlparse

url = 'https://github.com/pedromourabarros'
with sync_playwright() as p:
    b = p.chromium.launch(channel='chrome')
    for w in [1440,390,320,768]:
        q=b.new_page(viewport={'width':w,'height':920},is_mobile=w<500,has_touch=w<500,
                     color_scheme='dark' if w in (1440,320) else 'light')
        res=q.goto(url,wait_until='domcontentloaded')
        print('PAGE',w,res.status,q.title())
        a=q.locator('article.markdown-body').first
        if not a.count():
            print('ERROR',q.locator('body').inner_text()[:170])
            continue
        a.locator('img').evaluate_all("imgs=>imgs.forEach(i=>i.loading='eager')")
        q.wait_for_timeout(1300)
        print('WIDTH',w,a.evaluate('a=>[a.clientWidth,a.scrollWidth,document.documentElement.scrollWidth]'))
        for d in a.locator('details > summary').all():
            d.click(timeout=4000)
            print('DETAILS',d.evaluate('x=>x.parentElement.open'))
            d.click()
        print('IMAGES',a.locator('img').evaluate_all("""imgs=>imgs.map(i=>[i.currentSrc.split('/').pop(),i.naturalWidth?Math.round(i.width):'ERROR',Math.round(i.y)])"""))
        if w in (1440,390,320,768):
            im=Image.open(io.BytesIO(a.screenshot(timeout=15000))).convert('RGB')
            im=im.crop((0,0,im.width,round(im.width*.45)+145))
            buf=io.BytesIO()
            im.save(buf,'JPEG',quality=77)
            encoded=base64.b64encode(buf.getvalue()).decode()
            for i in range(0,len(encoded),6000):
                print('VIEW'+str(w),encoded[i:i+6000])
            for link in a.locator('a[href*=".pdf"]').all():
                href=link.get_attribute('href')
                try:
                    with q.expect_download(timeout=10000) as ev:
                        link.click(timeout=7000)
                    dl=ev.value
                    data=dl.path().read_bytes()
                    pdf=PdfReader(io.BytesIO(data))
                    body=' '.join(page.extract_text() for page in pdf.pages).lower()
                    print('DOWNLOAD',w,dl.suggested_filename,len(data),len(pdf.pages),'Pedro' if 'pedro' in body else 'unknown',[(word,body.count(word)) for word in ['experiência','experience','desenvolvedor','developer','dados','data']])
                except Exception as e:
                    print('FAIL',href,str(e)[:150])
                    if q.url!=url: q.goto(url)
            if w in (390,1440):
                for link in a.locator('p[align="center"] a[href]').all():
                    href=link.get_attribute('href')
                    if 'linkedin' in href or '.pdf' in href or 'github.com/' in href and '?tab=' not in href:continue
                    try:
                        with q.context.expect_page(timeout=3500) as new:
                            link.click(modifiers=['Control'],timeout=3500)
                        x=new.value
                        x.wait_for_load_state('domcontentloaded',timeout=10000)
                        print('LINK',w,href,x.url.split('?')[0],x.title()[:85])
                        x.close()
                    except Exception as e: print('FAIL',href,str(e)[:90])
        q.close()
