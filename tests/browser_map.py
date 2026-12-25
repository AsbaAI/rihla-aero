"""Compare every rendered first leg with the passenger's oriented instruction."""
import os
from itertools import product

from playwright.sync_api import expect, sync_playwright
from browser_directions import demo
from services.core.app import DEMO
from services.terminal.navigation import navigate, ORIGINS, POIS


def routes():
    targets = [p["id"] for p in POIS] + ["node.checkin"]
    found = {}
    for kiosk, dest, accessible, coffee in product(
            ORIGINS, targets + ["RX101", "RX102", "RX103"], (False, True), (False, True)):
        flight = dest.startswith("RX")
        decision = navigate(DEMO, kiosk, dest if flight else None, None if flight else dest,
                            False, coffee, accessible, [])
        if decision["decision"] == "GUIDE":
            plan = decision["payload"]
            found[tuple(plan["edge_ids"])] = (kiosk, plan)
    return list(found.values())


def exercise(page, host):
    page.goto(host)
    page.locator('[data-flight="RX103"]').click()
    page.locator('#planTab').click()
    surface = page.locator('#map')
    for value in ('Zone 1', 'Café', 'Pharmacie', 'B04', 'B01', 'Formalités'):
        expect(surface).to_contain_text(value)
    surface.get_by_role("button", name="Agrandir").click()
    assert surface.locator('.mapViewport').evaluate("v => v.scrollWidth > v.clientWidth")
    surface.get_by_role("button", name="Vue entière").click()
    assert surface.locator('.mapViewport').evaluate("v => v.scrollWidth === v.clientWidth")
    page.locator('#end').click()
    count = page.evaluate("""async routes => {
      const {renderMap} = await import('/map.js');
      const {orientPlan} = await import('/arrow.js');
      const {label} = await import('/labels.js');
      const div = document.body.appendChild(document.createElement('div'));
      let count = 0;
      for (const [kiosk, route] of routes) for (const degrees of [0,90,180,270]) {
        const plan = structuredClone(route);
        orientPlan(plan,degrees);
        for (const lang of ['fr','en','ar','es','ma']) {
          div.dir = ['ar','ma'].includes(lang) ? 'rtl' : 'ltr';
          renderMap(div,plan,id=>id.startsWith('gate.')?id.slice(5):label(id,lang),kiosk,degrees);
          if(kiosk==='B03' && (div.querySelector('[data-place="node.checkin"]') ||
              div.querySelector('[data-place="node.hallB"] text').textContent!=='B03'))
            throw Error('Invalid gallery origin');
          const line = div.querySelector('.routeStroke');
          const [a,b] = Array.from(line.points,p=>p.matrixTransform(line.getScreenCTM()));
          const dx=b.x-a.x,dy=b.y-a.y;
          const turn=Math.abs(dx)>Math.abs(dy)?(dx<0?'left':'right'):(dy<0?'straight':'backTurn');
          if(turn!==plan.steps[0].turn || !line.getTotalLength() ||
             div.querySelectorAll('.routeDestination').length!==1)
            throw Error([lang,kiosk,plan.edge_ids,degrees,turn,plan.steps[0].turn].join(' '));
          if(degrees===0){
            const texts = [...div.querySelectorAll('text')];
            const pharmacy=texts.find(t=>t.textContent===label('mapPharmacy',lang));
            const cafe=texts.find(t=>t.textContent===label('poi.cafe',lang));
            for (const el of [pharmacy,cafe])
              if(el.getBoundingClientRect().right>div.getBoundingClientRect().x+div.clientWidth/2)
                throw Error('Services should remain on the left');
          }
          count++;
        }
      }
      div.remove();
      return count;
    }""", routes())
    print(count, 'plans vérifiés sur B01, B02 et B03')


if __name__ == "__main__":
    with demo() as host, sync_playwright() as pw, pw.chromium.launch(
            executable_path=os.getenv("RIHLA_BROWSER")) as browser:
        page = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        exercise(page, host)
        assert not errors, errors
