# 시장박사 (dr-market)

장 보기 전에 동네 전통시장(길동복조리·둔촌역·암사종합시장)이 마트보다 싼지 알려주는 웹 페이지.

## 구조
- `template.html` 화면, `ic.js` 품목 아이콘, `static/` 공유 미리보기 이미지
- `pipeline.py` aT 일별 소매가격(서울)을 받아 `data/*.json`을 만들고 `site/index.html`로 빌드
- `data/survey.json` 현장 조사 가격과 시장 소식 (직접 기록)
- `.github/workflows/deploy.yml` 평일 하루 두 번 자동 갱신 후 GitHub Pages로 배포

## 설정 (한 번만)
1. Settings → Secrets and variables → Actions → **Secrets**: `KAMIS_KEY` = 공공데이터포털 인증키
2. (선택) 주소를 바꿀 때만 Variables에 `SITE_URL` 설정. 기본값은 https://sinjhya.github.io/dr-market
3. Settings → Pages → Source: **GitHub Actions**
4. Actions 탭 → "가격 갱신과 배포" → Run workflow 로 첫 배포
