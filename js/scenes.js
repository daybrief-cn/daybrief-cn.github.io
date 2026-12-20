'use strict';
// A publisher, audience or edition alone never establishes a place or event.
const Scenes = (() => {
const labels = {
 park:'滨江文体公园', sport:'体育场与跑道', theater:'滨江剧院', winterSport:'冬季体育场馆',
 delivery:'乡镇物资转运', rescue:'山村救援安置', snow:'山区降雪', power:'输电线路',
 river:'滨江步道', rail:'铁路出行', school:'校园接送', campus:'校园', study:'书桌与文具',
 community:'社区街区',policy:'公共服务大厅',tech:'科技园区',city:'城市商务区', clinic:'社区医疗服务', summit:'国际交流', landscape:'山湖'
};
const goods=/物资.{0,10}(?:调拨|增调|调运|转运|发放|搬运|运抵|到位|送达|送到|驰援|送往|运输|捐赠|运送|汇聚|抵达|运到|发往|启运)|(?:转运|运送|运输|增拨|增调|捐赠|运抵|发放|调拨|配送|送达|驰援|搬运|调运).{0,10}物资/;
const hazard=/震区|地震|救灾|抗震|受灾|灾区|安置点|灾民|洪灾|洪涝|山洪|泥石流|山体滑坡/;
const snowWeather=/降雪|下雪|雨雪|覆冰|暴雪|积雪|冰冻|风雪|寒潮|严寒|大雪|冒寒|结冰/;
// Prefer the actual headline. Subsections are more specific than broad channels.
const categories = new Map([
 ['community','民生 民生服务 民生保障 社会热点 浙江本地 本地生活'],
 ['campus','学生 教育 教育与人才 实习就业'],['study','考试考证'],
 ['policy','国家政策 时政大事 政策 政务'],['city','财经 商业 财税报销 经营政策 股市行情 银行与理财'],
 ['tech','科技与AI AI动态 数码产品 科技数码 科技'],['clinic','医疗健康'],
 ['park','娱乐 文体休闲 周末休闲 文体娱乐 体育'],['theater','影视 音乐 影视综艺'],
 ['sport','体育赛事'],['river','交通出行'],['landscape','国际 军事 突发']
].flatMap(([name,keys])=>keys.split(' ').map(key=>[key,name])));
function choose(e){
 if(e.story==='football')return 'sport';
 if(e.story==='screen')return 'theater';
 if(e.story==='space')return 'landscape';
 const title=[e.title,e.original].filter(Boolean).join(' ').replace(/\s/g,'');
 const detail=[e.deck,e.summary,e.scope].filter(Boolean).join(' ');
 if(/(?:地震|震区|救灾|物资|防灾).{0,10}(?:科普|谣言|演练)|防灾演练|应急演练/.test(title))return 'landscape';
 if(/救灾物资.{0,6}(?:储备标准|管理办法|采购制度)|物资储备条例/.test(title))return 'policy';
 if(/复课|恢复.{0,8}(线下教学|上课)|校车|家长接送|放学|校门/.test(title))return 'school';
 if(goods.test(title))return 'delivery';
 if(/输电|电网|供电|电力负荷|电力供应/.test(title))return 'power';
 if(/河堤|滨江步道|沿江步道|滨河步道|河岸修复/.test(title))return 'river';
 if(/海上救援|水上救援|海上搜救|海难/.test(title))return 'landscape';
 if(hazard.test(title)){
  if(/救援|搜救|排险|安置|搭建帐篷/.test(title))return 'rescue';
  if(goods.test(detail)&&!/搜救|人员救援|排查|转移群众/.test(title))return 'delivery';
  if(/救灾|救援|安置|排险|搜救|抢险/.test(title+detail))return 'rescue';
  return snowWeather.test(title)?'snow':'landscape';
 }
 if(/文体公园|体育公园|文体中心|球场.{0,8}剧场/.test(title))return 'park';
 if(/大冬会|冬奥|冰球|冬运会|冰雪赛事|滑雪比赛/.test(title))return 'winterSport';
 if(/剧院|剧场|演出|演唱会|音乐节|话剧|歌剧|晚会|春晚|舞台剧|戏曲|戏剧|音乐会/.test(title))return 'theater';
 if(/篮球|排球|乒乓球|羽毛球|网球/.test(title))return 'park';
 if(/足球|田径|马拉松|体育场|奥运|全运会|亚运会|运动会|世界杯|中超|英超|城市联赛/.test(title))return 'sport';
 if(/文体休闲|体育赛事/.test(title))return 'park';
 if(/12306|高铁|动车组|铁路|火车票|列车|火车站/.test(title))return 'rail';
 if(snowWeather.test(title))return 'snow';
 if(/研考|考研|考试|高考|中考|统考|准考证|考场|考生|考点|文具|图书馆|自习室/.test(title))return 'study';
 if(/校招|校园|双选会|中小学|学校|高校|大学生|招生|毕业生|开学|幼儿园/.test(title))return 'campus';
 if(/社区卫生|基层医疗|医疗机构|医院|门诊|就医|诊所|流感季|疾病防控|疫苗接种/.test(title))return 'clinic';
 if(/G20|二十国集团|国际峰会|联合国大会|多边峰会|外交部长会议/i.test(title))return 'summit';
 if(/金融|社融|财政|货币政策|股市|证券|银行|税务|经济工作|企业服务|就业市场|营商|经济增长|商务区|写字楼|自贸|工业增加值|住宅|住房|租赁住房|公积金/.test(title))return 'city';
 if(/电影|影院|综艺|影视|电视剧|上映|票房/.test(title))return 'theater';
 if(/养老|民生|托育|社保|供暖|菜市场|社区服务|食品安全/.test(title))return 'community';
 if(/人工智能|半导体|量子计算|芯片|机器人|算力|科技园/.test(title))return 'tech';
 if(/三农|乡村振兴|农田|自然风光|湿地|花海|风景区/.test(title))return 'landscape';
 if(/国务院|发布条例|政务服务|实施细则|管理办法|政策解读|中央宣讲团|五中全会/.test(title))return 'policy';
 if(/商业|财经/.test(e.category||'')&&/企业|市场|投资|消费|经济|利率/.test(title))return 'city';
 if((e.title||'').length<16&&goods.test(detail)&&hazard.test(detail))return 'delivery';
 return categories.get(e.sub)||categories.get(e.category)||'landscape';
}
let serial=0;
function draw(which){
 const id='dh-scene-'+(++serial)+'-';
 const v=c=>c[0]==='@'?'url(#'+id+c.slice(1)+')':c==='none'?'none':'var(--'+c+')';
 const fill=(c,alpha)=>' fill="'+v(c)+'" opacity="'+alpha+'"';
 const path=(d,c,a=1)=>'<path d="'+d+'"'+fill(c,a)+'/>';
 const line=(d,c,t=1,a=1,style='')=>'<path fill="none" d="'+d+'" stroke="'+v(c)+'" stroke-width="'+t+'" opacity="'+a+'" '+style+'/>';
 const circle=(x,y,r,c,a=1)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'"'+fill(c,a)+'/>';
 const oval=(x,y,rx,ry,c,a=1)=>'<ellipse cx="'+x+'" cy="'+y+'" rx="'+rx+'" ry="'+ry+'"'+fill(c,a)+'/>';
 const rect=(x,y,w,h,c,a=1,r=0)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'"'+fill(c,a)+'/>';
 const group=(x,y,sc,inside,at='')=>'<g transform="translate('+x+' '+y+') scale('+sc+')" '+at+'>'+inside+'</g>';
 const rep=(n,fn)=>Array.from({length:n},(_,j)=>fn(j)).join('');
 const rand=k=>{let a=Math.sin(k*19.921+76)*748.242;return a-Math.floor(a)};
 const grad=(name,colors,cross=false)=>'<linearGradient id="'+id+name+'" x1="0" x2="'+(cross?1:0)+'" y1="0" y2="'+(cross?0:1)+'">'+colors.map((k,i)=>'<stop offset="'+i/(colors.length-1)+'" stop-color="'+v(k)+'"/>').join('')+'</linearGradient>';
 const defs='<defs>'+grad('dawn',['sky','mid','horizon'])+grad('river',['aqua','lake','glass'])+grad('metal',['roof','metal','shade'],true)+grad('rim',['shade','roof','mist','metal'],true)+grad('end',['coral','red61','glow'],true)+grad('bank',['leaf','trees','ink61'])+grad('window',['glass','shade','lit'])+
 '<radialGradient id="'+id+'halo"><stop stop-color="var(--orb)" stop-opacity=".5"/><stop offset="1" stop-color="var(--glow)" stop-opacity="0"/></radialGradient><pattern id="'+id+'stairs" patternUnits="userSpaceOnUse" width="8" height="6">'+rect(0,0,8,2,'ink61',.32)+'</pattern></defs>';
 const pine=(x,y,k,c)=>group(x,y,k,rect(-1,-38,3,39,c)+path('M0-74 -9-40 -5-42 -15-22 -10-24 -20-4 6-7 16-4 11-24 16-20 6-43 10-40Z',c));
 const forest=(x,y,n,k,c,gap=17)=>rep(n,j=>pine(x+j*gap,y+rand(j+9)*8,k*(.36+rand(3*j+19)*.74),c));
 const tree=(x,y,k,c='trees')=>group(x,y,k,rect(-2,-42,4,43,'ink61')+path('M0-41q-22-3-24-22t14-26Q-4-109 10-95q12 5 10 21Q36-47 0-41',c)+path('M-14-51Q7-49 9-95Q27-87 18-74Q32-43 0-41Z','ink61',.19)+line('M0 0v-65m0 25-10-18m10 10 11-15','ink61',2));
 const trees=(x,y,n,sz)=>rep(n,j=>tree(x+j*17,y,sz*(.55+rand(13*j)*.39),j%3?'trees':'leaf'));
 const stars=group(0,0,1,rep(96,j=>circle(1000*rand(j),150*rand(43+j),.38+rand(j+113),j%3?'orb':'roof',.52+rand(j+8)*.43)),'style="opacity:var(--star)"');
 const sunx=({delivery:299,rescue:285,snow:299,power:612,sport:744,winterSport:744,city:661,theater:699,school:278,campus:278,river:465,rail:691,clinic:701,summit:698,study:627})[which]||509;
 const sky=rect(0,0,1000,256,'@dawn')+stars+circle(sunx,92,132,'@halo')+circle(sunx,92,39,'orb',.12)+circle(sunx,92,31,'orb')+
 group(0,0,1,path('M0 64 39 58 54 60 130 49 199 53 224 48 274 47 303 50 255 49 231 57 158 57 78 69 44 66 0 72ZM572 37 698 33 767 36 808 28 894 30 853 32 825 31 777 41Z','mist',.45)+path('M198 99 301 92 329 97 383 94 357 100 329 102 298 98ZM746 88 814 75 861 73 893 68 936 71 1000 60V76L910 75 859 82Z','mist',.54)+line('M36 84h67m125-20h47m169 21h81m-20-5h60m145-10h57m95-26h99','orb',1.8,.64),'style="opacity:var(--fog)"')+
 group(208,69,.75,line('M0 0q8-3 15 6Q15-2 29-5M40-7q5-4 11 3 2-8 10-8m-23 26q6-2 11 4 4-6 9-6','ink61',2,.85));
 const land=path('M0 147 38 133 86 138 131 112 164 108 204 119 276 90 320 113 385 126 449 110 523 137 665 98 704 114 745 110 813 129 891 114 944 91 1000 112V248H0Z','far',.68)+path('M0 83 94 120 144 135 167 131 264 170 393 141 438 148 511 128 570 151 622 156 741 132 790 144 916 117 1000 85V246H0Z','ridge')+
 path('M0 120 95 162 126 160 272 184 393 167 449 179 565 168 611 174 709 159 793 151 832 155 955 110 1000 132V249H0Z','hill');
 function skyline(x,y,count,k){
  return group(x,y,k,rep(count,i=>{
   const h=28+Math.floor(96*rand(i+2)),w=13+Math.floor(15*rand(i+15));
   return group(i*24,0,1,rect(0,-h,w,h,'shade')+rect(-1,-h,(w+1)*.35,h,'glass',.48)+(i%4?'':rect(3,-h-6,w-8,6,'glass',.58)+rect(5,-h-16,1,12,'glass'))+
    rep(Math.floor(h/9)-1,j=>line('M3 '+(-h+6+j*9)+'h'+(w-6),j%5?'metal':'lit',2,rand(i+j*3)*.78,'stroke-dasharray="3 2"')));
  }),'opacity=".69"');
 }
 const water=()=>rect(0,222,1000,180,'@river')+rep(156,i=>rect(1000*rand(i+82),224+rand(i+8)*150,3+rand(i)*45,.35+rand(i+150),i%3?'aqua':'glass',.12+rand(i+7)*.38))+
 rep(49,i=>rect(sunx-65+rand(i+70)*85,224+rand(i+17)*130,5+rand(i+30)*68,1+rand(i)*1.8,'orb',.65-rand(i*3)*.33));
 const shore=path('M0 212Q250 200 493 211T1000 193V232H0Z','trees')+rect(0,225,1000,7,'ink61')+rect(0,225,1000,1.8,'glow',.91);
 function person(x,y,k,c,flip=false,job=false){
  return group(x,y,(flip?-k:k)+' '+k,oval(5,1,16,1.9,'shadow61',.38)+line('M-1-17 -6 0M1-17 5-9 9-3','ink61',4,1,'stroke-linecap="round"')+line('M-6 0h4M9-3l2 2','shirt',2)+rect(-4,-31,10,17,c,1,4)+circle(1,-35,4,'skin')+path('M-3-33q-4-9 6-7l4 4-7-1-2 5Z','ink61')+line('M0-28l6 9 7-4','ink61',3)+line('M2-28l5 8 6-3',c,2)+(job?path('M-4-36q0-10 9-4l2 4h2v2H-5Z','glow')+rect(-4,-22,10,2,'shirt'):'')+(job&&which==='delivery'?rect(8,-29,11,11,'sand')+rect(12,-29,2,5,'roof'):''));
 }
 function runner(x,y,k,c){
  const alternate=c==='glow';
  const legs=alternate?'M0-18 -5-9 -11 0M-1-19 9-11 5-6':'M-1-19 -10-9 -21-13M-2-19 10-12 7 0';
  return group(x,y,k,oval(0,1,21,1.8,'shadow61',.31)+line(legs,'ink61',4.2,1,'stroke-linecap="round" stroke-linejoin="round"')+line(alternate?'M-13 0h6M4-7l4 2':'M6 0h6M-21-14l-2 4','shirt',2.3)+path('M-6-19 -3-31Q0-36 6-31L2-17Z',c)+line(alternate?'M3-31l-8 6-3 6M2-31l9 5 5-7':'M3-31l6 7 7-7M1-30l-9 3-3 7',c,3.2,1,'stroke-linecap="round" stroke-linejoin="round"')+circle(4,-37,4.4,'skin')+path('M0-36q-3-9 8-6l2 4H3l-3 5Z','ink61')+(alternate?path('M0-40q-12-4-14 8 8-5 15-5Z','ink61'):''));
 }
 const lamps=(x,y,n,g,k)=>rep(n,j=>group(x+g*j,y,k,rect(-1,-45,2,46,'ink61')+circle(0,-47,12,'@halo')+circle(0,-47,3.1,'orb')));
 const lampTower=(x,y)=>group(x,y,1,line('M0 0v-88m-13-1 13 19 13-19','ink61',2.7)+rect(-17,-98,34,13,'glass')+rep(12,j=>circle((j%6)*5-12.5,-94+5*Math.floor(j/6),1.65,'orb'))+circle(0,-91,35,'@halo'));
 function stadium(x,y,k){
  const shell=path('M-213-60Q-211-115-5-112 200-115 214-60L188-6Q0 18-190-6Z','@metal')+
  oval(0,-62,214,54,'@rim')+oval(0,-65,176,38,'glass')+oval(0,-63,168,32,'@end')+oval(0,-56,156,26,'trees')+oval(0,-55,145,22,'field')+
  line('M-96-71H95L117-43H-118ZM0-71V-43M-93-62h21l-5 11h-27M94-62H73l6 11h26','shirt',1.45,.8)+oval(0,-56,15,5,'none').replace('/>',' stroke="var(--shirt)" stroke-width="1.2"/>')+
  path('M-214-65Q-116-12 0-27T214-65L197-15Q159 12 8 6T-202-12Z','glass')+
  path('M-214-75Q-144-12 0-30 112-44 214-78L212-59Q110-19-5-15T-214-63Z','@rim')+
  rep(50,j=>{const t=j/49,xx=-204+t*408,h=-64+46*Math.sin(t*Math.PI)**.9-12*Math.sin(2*t*Math.PI)*-1;
   return line('M'+xx+' '+(h+4)+'L'+(xx*.96+5)+' '+(-12+18*Math.sin(t*Math.PI)),j%6===0?'roof':'metal',3,.93)+line('M'+(xx+8)+' '+(h+4)+'L'+(xx*.95)+' '+(-12+18*Math.sin(t*Math.PI)),'lit',1.3,.78)});
  return group(x,y,k,lampTower(-154,-55)+lampTower(151,-55)+shell+path('M-216-74Q-135-27 0-30T216-75L213-64Q42-6-74-22T-216-74','roof')+
  line('M-195-15Q-56 28 197-17','lit',3)+rect(-195,-6,390,13,'ink61')+rep(52,j=>rect(-189+j*7.35,-4,4,9,j%6?'lit':'shade',.94))+rect(-202,7,407,4,'metal'));
 }
 function theater(x,y,k){
  return group(x,y,k,rect(-155,-50,315,53,'@window')+rep(42,i=>rect(-148+7.4*i,-51,2.15,53,'trees'))+
   path('M-186-31Q-115-53-75-123Q-25-114 35-38Z','@metal')+path('M-179-30Q-100-39-21-165Q10-133 32-31Z','@rim')+
   path('M-118-27Q5-52 43-146Q94-61 124-35Z','@metal')+path('M-35-27Q30-48 105-106Q111-62 172-30Z','@rim')+
   path('M-179-32Q-52-68-21-164Q-70-76-165-43ZM-115-28Q30-61 43-147Q0-61-115-28ZM-25-28Q57-41 105-107Q54-64-25-28Z','roof')+
   rep(8,i=>line('M'+(-102+i*6)+' -30Q'+(i*11-20)+' -51 43 -142','roof',1.3,.74))+
   path('M-176-25Q-85-63 0-35T170-32L155-22Q86-4 0-26T-165-18Z','roof')+line('M-179-20Q-94-58-6-29T178-27','lit',2)+rect(-182,0,359,7,'roof')+rect(-190,8,378,5,'shade'));
 }
 const park=()=>path('M0 263Q242 282 433 305C694 339 798 262 1000 258V400H0Z','@bank')+path('M0 306Q221 297 455 327T1000 283V313Q753 392 478 355T0 343Z','sand')+
 path('M0 324Q221 315 455 345T1000 300V327Q753 411 478 372T0 362Z','red61')+
 line('M0 328Q221 319 455 349T1000 304M0 345Q221 333 455 364T1000 318','orb',1.6,.9)+line('M0 338Q221 326 455 356T1000 311','orb',1.2,.9,'stroke-dasharray="13 12"')+
 lamps(160,301,3,72,1)+lamps(692,314,3,76,1)+person(282,323,.9,'orb')+person(267,323,.75,'red61')+person(693,334,1.08,'shirt',true)+runner(429,351,1.21,'red61')+runner(507,358,1.38,'glow')+runner(800,337,1.04,'shirt')+
 tree(96,314,1.6,'fir')+tree(158,310,1.12,'leaf')+tree(875,298,1.1,'trees')+tree(923,301,1.6,'fir')+path('M0 354Q146 333 323 392H0ZM1000 328Q879 339 795 391H1000Z','trees');
 function boardwalk(){
  const banner=(x,y,k)=>group(x,y,k,rect(0,-119,3,119,'ink61')+rect(-1,-117,36,2,'ink61')+path('M4-114H34V-52L19-63 4-52Z','red61')+circle(19,-95,10,'glow')+path('M4-65V-79L12-88 25-79 34-84V-71Z','glass'));
  const cycle=(x,y,k)=>group(x,y,k,[-16,16].map(u=>circle(u,0,12,'none').replace('/>',' stroke="var(--ink61)" stroke-width="2.5"/>')).join('')+line('M-16 0 -7-14 0 0H-16L10-12 -7-14M16 0 8-19 14-21','red61',2.9)+path('M-12-17 -1-33 8-29 -6-14Z','glow')+line('M-7-15 5-10 1 0M3-29 8-22 14-21','ink61',3.6)+circle(8,-35,5,'skin')+path('M1-36q5-13 13 0Z','ink61'));
  return path('M0 297Q334 272 532 308T1000 261V390H0Z','sand')+path('M0 348Q400 300 597 338T1000 298V392H0Z','shade')+line('M0 348Q400 300 597 338T1000 298','roof',3)+
   lamps(184,291,6,75,.76)+lamps(736,294,4,58,.8)+tree(153,315,1.57,'trees')+tree(891,310,1.65,'fir')+
   (which==='theater'?banner(228,309,.97)+banner(789,320,1.05)+person(359,316,1.25,'shirt')+person(385,316,1.06,'red61')+person(573,339,1.1,'glow',true)+person(600,339,1.4,'glass',true)+person(718,333,.96,'orb',true)+
   path('M290 364h407l-8-26H295Z','trees')+rep(13,i=>circle(301+i*32,339,13+rand(i)*8,i%4?'fir':'leaf')):cycle(589,356,1.35)+cycle(453,347,1.51)+person(228,312,1.11,'shirt')+person(256,311,1.27,'red61'));
 }
 function cultural(){
  const venues=which==='park'?stadium(294,210,.86)+theater(677,211,.94):which!=='theater'?stadium(458,213,1.26):theater(481,201,1.1);
  return skyline(46,202,15,.63)+skyline(495,206,21,.7)+water()+shore+trees(0,222,22,.39)+trees(540,223,25,.46)+venues+trees(12,227,8,.41)+trees(853,227,10,.43)+lamps(106,225,20,42,.44)+
   rep(40,j=>rect(105+j*21,236,3+rand(j)*5,6+rand(j+5)*30,'glow',.23))+
   rep(73,j=>rect(118+766*rand(j+10),238+rand(j+62)*41,3+rand(j)*25,2,j%2?'glow':'aqua',.63))+(which==='theater'?boardwalk():park());
 }
 function snowhouse(x,y,k){
  return group(x,y,k,rect(-36,-30,74,33,'metal')+path('M-36-31 -17-54 3-31V2H-36Z','roof')+path('M-44-29 -17-55 24-55 46-29 0-29 -17-45 -37-29Z','spray')+path('M-16-45 0-29 45-29 39-25 0-25Z','glass')+rect(-22,-22,11,23,'glass')+rect(7,-21,21,13,'lit')+line('M17-21v13','glass',2));
 }
 function van(x,y,k){
  return group(x,y,k,oval(1,2,99,7,'ink61',.37)+rect(-86,-21,161,12,'ink61')+rect(-87,-78,116,56,'roof',1,3)+rect(-83,-74,110,49,'metal')+
   rep(13,j=>rect(-79+8*j,-72,2,45,'roof',.56))+rect(-86,-30,113,4,'red61')+path('M-89-79h7v57h-7Z','glass')+
   path('M32-59H64L84-36 88-17Q88-12 82-12H32Z','red61')+path('M40-53H61L75-36H40Z','glass')+path('M42-51H56L42-38Z','shade')+rect(38,-31,9,3,'ink61')+rect(78,-26,11,6,'orb')+rect(81,-17,10,5,'metal')+
   [-64,-39,59].map(z=>circle(z,-10,12,'ink61')+circle(z,-10,6.5,'metal')+circle(z,-10,3,'glass')).join('')+rect(-97,-18,12,5,'shade'));
 }
 function deliveryLandscape(){
  return path('M0 141 129 47 207 94 286 117 443 31 588 146 677 109 760 56 815 92 896 40 1000 102V249H0Z','hill')+
   path('M0 141 129 47 207 94 135 75 119 81 126 68 82 103 86 89ZM281 120 443 31 548 114 459 68 478 94 431 61 400 86 399 71 363 95 368 85ZM649 134 760 56 814 93 759 74 747 95 735 85ZM791 97 896 40 1000 102 921 69 935 90 895 58 882 73 867 65Z','spray',.97)+
   path('M0 128 138 158 201 140 412 208 690 99 785 160 1000 135V254H0Z','trees')+forest(0,219,51,.82,'trees',20)+
   path('M0 182Q303 233 545 180T1000 143V400H0Z','metal')+rep(12,j=>snowhouse(122+j*66,194+rand(j+81)*23,.42+rand(j+12)*.47))+forest(30,225,26,.7,'fir',38)+
   path('M0 194Q206 248 535 208T1000 187V400H0Z','spray')+
   path('M591 209C342 220 262 235 539 249Q846 272 1020 390H-20V338Q95 257 404 258Q103 228 591 209','shade')+
   path('M588 210Q387 222 437 229Q753 259 1000 216V245Q764 289 495 247T588 210','roof')+
   path('M0 351Q355 266 1000 343V400H0Z','metal')+line('M425 275Q675 269 893 349','spray',4,.78,'stroke-dasharray="24 19"')+snowhouse(728,237,1.38)+snowhouse(852,234,1.13)+forest(834,253,8,1.54,'fir',22);
 }
 function delivery(){
  return deliveryLandscape()+van(364,237,.27)+van(263,310,.82)+van(588,335,1.22)+
   group(403,320,1,rect(-40,2,69,6,'cargo')+rect(-37,-19,62,20,'cargo')+rect(-36,-40,36,20,'sand')+line('M-20-39v18M-17-18V0M9-18V0','lit',3))+
   person(450,324,1.4,'red61',true,true)+person(330,328,1.44,'red61',false,true)+person(767,320,1.25,'glow',true,true)+
   path('M0 291Q144 304 212 361Q488 385 710 364T1000 278V400H0Z','spray')+forest(0,349,7,2.58,'fir',24)+forest(887,336,5,1.94,'trees',26);
 }
 const bridge=()=>path('M0 192H1000V338H982Q895 100 806 338H778Q694 100 604 338H574Q485 100 402 338H376Q288 100 200 338H175Q80 100 0 338Z','shade')+
   line('M0 193H1000','roof',5)+line('M0 201H1000','glass',5)+line('M0 183H1000','ink61',2)+rep(62,j=>rect(j*17,182,1.4,9,'glass'));
 function train(){
  return water()+bridge()+group(54,141,1,path('M-70 0H493Q552 1 606 35L622 43Q626 49 603 49H-70Z','roof')+path('M-70 37H607L616 41H-70Z','red61')+path('M504 4Q554 7 598 35L541 27Z','glass')+
  rep(25,j=>rect(-57+j*22,9,18,15,'glass',1,4))+rep(4,j=>rect(54+j*132,0,5,46,'shade'))+rect(594,37,14,2,'lit'))+
  forest(37,338,13,1.75,'trees',16)+forest(800,338,13,2,'fir',17)+path('M0 265Q190 311 393 390H0ZM1000 277Q740 317 648 392H1000Z','trees');
 }
 function school(){
  const facade=rect(202,152,600,129,'roof')+path('M175 155 212 124 786 124 827 155Z','coral')+rect(195,154,612,7,'red61')+
   rep(3,i=>rect(202,193+37*i,600,7,'sand')+rep(20,j=>rect(211+29*j,166+37*i,21,22,'glass')+rect(214+29*j,167+37*i,7,19,'aqua',.7)))+
   rect(438,131,131,149,'sand')+path('M448 280V136L503 77 559 136V280Z','roof')+path('M421 142 503 63 585 142H564L503 87 442 142Z','red61')+circle(503,143,23,'glass')+circle(503,143,19,'orb')+line('M503 129V143l10 4','glass',3)+path('M473 280V219a30 30 0 0 1 60 0V280Z','glass')+rect(453,270,101,15,'metal');
  return rect(0,213,1000,170,'field')+facade+trees(26,283,12,1.02)+trees(780,283,12,.99)+path('M0 282H1000V365H0Z','shade')+line('M0 336H1000','roof',3,.68,'stroke-dasharray="40 30"')+(which==='school'?group(255,232,1.14,rect(0,0,199,70,'glow',1,10)+rect(185,38,39,32,'glow',1,6)+rep(8,i=>rect(7+i*24,10,20,25,'glass',1,4))+rect(2,46,200,5,'coral')+circle(38,69,13,'ink61')+circle(173,69,13,'ink61')+circle(38,69,6,'metal')+circle(173,69,6,'metal')):person(334,313,1.52,'red61')+person(361,314,1.42,'shirt')+person(463,330,1.55,'glass',true))+person(590,316,1.23,'shirt')+person(610,316,.86,'red61')+person(699,337,1.53,'glow',true)+person(674,336,1.09,'shirt')+tree(109,349,1.9,'fir')+tree(858,349,1.96,'trees')+rect(0,362,1000,30,'leaf');
 }
 function town(){
  return skyline(0,223,31,1.4)+water()+shore+
    (which==='river'?bridge()+boardwalk():group(377,225,1,rep(6,j=>{
     let h=[96,143,182,115,75,62][j];
     return group(j*47-52,0,1,rect(0,-h,44,h,'@metal')+rect(0,-h,12,h,'glass')+rect(5,-h-7,30,7,'shade')+
     rep(Math.floor(h/8)-1,r=>line('M14 '+(-h+5+r*8)+'h27',r%6?'glass':'lit',4,.82,'stroke-dasharray="4 2"')));
    }))+lamps(10,226,42,24,.58)+rep(75,j=>rect(180+rand(j)*620,234,2+rand(j)*4,10+rand(j+35)*61,j%3?'lit':'shade',.3))+
    line('M0 314Q320 372 634 317T1000 283','ink61',15)+line('M0 306Q320 364 634 309T1000 275','lit',4)+line('M230 390V252M798 390V221','glass',11)+line('M0 313Q120 323 230 252Q483 405 798 221Q897 287 1000 282','ink61',3));
 }
 function village(){
  const base=deliveryLandscape();
  if(which==='snow')return base+forest(274,307,13,1.14,'fir',24)+snowhouse(572,312,1.7)+snowhouse(685,300,.96);
  const tent=(x,y,k)=>group(x,y,k,oval(0,0,108,9,'glass',.28)+path('M-95 0 -43-76H38L95 0Z','metal')+path('M-92 0 -43-76 11 0Z','glow')+
   path('M11 0 -43-76H38L95 0Z','red61')+path('M-43-76 -97 0H-87L-43-62 8 0H17Z','roof')+path('M-43-52 -69 0H-12Z','ink61')+line('M-43-52 -62 0M-43-52 -23 0','sand',3)+
   rect(22,-35,32,19,'glass')+line('M38-35V-16M22-26H54','metal',2));
  return base+tent(388,286,.88)+tent(603,266,.6)+tent(667,313,.9)+person(210,308,1.32,'red61',false,true)+person(240,310,1.29,'glow',true,true)+
   person(485,335,1.7,'red61',false,true)+person(538,324,1.51,'glow',true,true)+person(586,322,1.27,'red61',true,true)+
   line('M290 320Q308 345 462 347T655 343','shade',4,.84,'stroke-dasharray="6 12"');
 }
 function lines(){
  const tower=(x,y,k)=>group(x,y,k,line('M-48 0 -12-170 0-240 12-170 48 0 M-42-22 32-68 -22-118 15-157 -8-202 0-240M42-22 -32-68 22-118 -15-157 8-202 0-240','ink61',4)+
   line('M-54-184H54L0-209ZM-71-143H71L0-171ZM-87-99H87L0-128Z','ink61',5));
  return deliveryLandscape()+tower(738,240,.54)+tower(336,328,1.21)+[-184,-143,-99].map((y,j)=>{
   const h=328+y*1.21, a=336+(54+17*j)*1.21;
   return line('M'+a+' '+h+'Q600 '+(h+99)+' 775 '+(240+y*.54)+'T1100 '+(h-18)+'M'+(672-a)+' '+h+'Q110 '+(h+52)+' -10 '+(h+19),'ink61',1.65);
  }).join('');
 }
 function lake(){
  return water()+forest(0,227,22,.91,'trees',15)+forest(678,227,23,1.12,'trees',16)+path('M0 192Q173 227 378 233L0 258ZM1000 202Q851 219 646 235L1000 260Z','trees')+
    path('M0 233 263 313 388 341 283 391H0ZM1000 249 725 306 668 343 830 391H1000Z','fir')+
    forest(54,313,13,1.91,'trees')+forest(763,319,11,1.7,'trees');
 }
 function desk(){
  return skyline(0,224,32,1.4)+rect(0,230,1000,190,'sand')+rect(0,223,1000,14,'roof')+
   [240,767].map(x=>rect(x,0,12,224,'roof')).join('')+
   group(346,287,1.13,oval(130,44,211,20,'glass',.25)+path('M-32-96H243L280 39H-66Z','red61')+
    path('M-28-111H242L273 31H-57Z','lit')+path('M-24-119Q60-133 111-108Q158-134 237-119L265 22Q186 4 111 26Q64 8 -50 22Z','roof')+
    line('M111-106V22','sand',3)+rep(8,j=>line('M'+(-9-j*2)+' '+(-93+j*13)+'q54-9 102 6m40-1q42-15 90-6','shade',2,.65))+
    path('M183-64 296 12 289 23 175-56 165-70Z','coral')+path('M165-70 185-65 177-55Z','glow'))+
    group(744,228,1.2,oval(10,31,63,9,'glass',.3)+rect(-18,-55,60,52,'roof',19)+rect(-10,-46,44,33,'sand',12)+rect(-56,-64,70,94,'@metal',12)+oval(-21,-61,35,9,'roof')+oval(-21,-60,31,7,'cargo'));
 }
 function neighborhood(){
  const block=(x,y,k)=>group(x,y,k,rect(0,-126,142,126,'roof')+rect(110,-126,32,126,'metal')+
   path('M-7-125 16-147H127L150-125Z','red61')+path('M110-125 96-147H127L150-125Z','coral')+
   rep(3,i=>rep(5,j=>rect(10+j*25,-109+i*30,14,18,(i+j)%4?'glass':'glow')+rect(8+j*25,-92+i*30,18,3,'shade')))+
   rect(39,-28,31,28,'glass')+rect(34,-30,42,6,'coral'));
  return skyline(0,211,34,1.32)+rect(0,225,1000,175,'leaf')+trees(10,232,58,.76)+
   rep(5,j=>block(40+j*183,242,[.96,1.22,.87,1.33,1.03][j]))+
   path('M0 260Q360 230 1000 257V288Q475 262 0 310Z','metal')+path('M0 317Q504 261 1000 306V395H0Z','sand')+
   lamps(106,280,8,112,.78)+rep(6,j=>tree(52+j*182,257,.62+rand(j)*.63))+
   rep(2,j=>group(278+j*358,334,1,rect(0,-23,90,8,'cargo')+rect(0,-43,90,12,'cargo')+line('M9-42v42M81-42v42','glass',5)))+
   person(457,325,1.45,'red61')+person(485,327,1,'shirt')+person(566,348,1.67,'glass',true)+tree(148,337,2)+tree(833,328,1.8);
 }
 function technology(){
  const lab=(x,y,k)=>group(x,y,k,rect(0,-104,198,103,'glass')+
   rep(5,i=>rect(-4,-106+21*i,206,5,'metal')+rep(13,j=>rect(3+j*15,-99+21*i,12,13,(j+2*i)%7?'aqua':'glow',.63))));
  return skyline(0,217,31,1.32)+trees(0,232,60,.81)+lab(104,233,1)+lab(631,240,1.27)+
   rect(344,86,292,155,'@window')+rep(16,j=>rect(350+j*18,86,4,155,'roof',.65))+
   path('M313 90 649 54 668 66 667 81 313 109Z','roof')+path('M313 109 667 81 625 95 347 118Z','shade')+
   rect(0,237,1000,160,'leaf')+path('M397 236H585L850 390H91Z','metal')+rect(0,269,1000,17,'sand')+
   group(742,104,.8,path('M-45 39 -20-9 15 39Z','glass')+path('M-86-85Q-74 48 59-7Z','roof')+
   line('M-84-84 -3-70 58-7M-3-70 -30-9','shade',4)+circle(-3,-70,6,'coral'))+
   lamps(117,294,7,131,.74)+person(419,323,1.56,'red61')+person(456,324,1.55,'glass')+tree(179,332,1.86)+tree(852,317,1.61);
 }
 function hall(){
  const health=which==='clinic';
  return skyline(0,223,30,1.5)+trees(32,241,55,.85)+rect(0,236,1000,161,'leaf')+
   rect(197,142,600,136,'metal')+rect(192,130,610,14,'roof')+
   rep(3,i=>rep(25,j=>rect(208+j*23,155+i*39,18,26,'glass')+rect(210+j*23,158+i*39,6,22,'aqua',.6)))+
   rect(374,87,252,193,'roof')+rect(364,80,272,14,'shade')+rect(397,176,206,105,'@window')+
   rep(10,j=>rect(399+j*22,176,3,105,'roof'))+rect(369,163,262,16,'metal')+
   (which==='policy'?path('M339 80 500 32 661 80Z','roof')+path('M384 73 500 43 616 73Z','metal')+
    rep(7,j=>rect(394+j*33,103,14,54,'metal')+rect(391+j*33,101,20,5,'shade')):health?path('M488 103H512V120H529V143H512V159H488V143H471V120H488Z','red61'):
      circle(500,128,28,'glass')+oval(500,128,13,26,'none').replace('/>',' stroke="var(--roof)" stroke-width="2"/>')+line('M474 128h52M477 116H523M477 140H523','roof',2))+
   path('M402 277H598L768 400H230Z','sand')+line('M369 283H631M351 291H649','roof',5)+
   (which!=='summit'?'':rep(12,j=>group(j<6?177+j*32:655+(j-6)*32,302,1,rect(0,-116,3,117,'glass')+path('M3-115q15-6 26 1v18q-14-8-26 0Z',['red61','glow','shirt','field'][j%4]))))+
   person(481,316,1.22,'red61')+person(461,314,1.23,'glass')+person(548,345,1.52,'shirt',true)+tree(154,322,1.5,'trees')+tree(880,322,1.8,'fir');
 }
 const subjects={park:cultural,sport:cultural,winterSport:cultural,theater:cultural,delivery,rescue:village,snow:village,power:lines,
  community:neighborhood,tech:technology,policy:hall,rail:train,school,campus:school,study:desk,river:town,city:town,clinic:hall,summit:hall,landscape:lake};
 const subject=subjects[which]();
 const flakes=(which==='snow'||which==='winterSport')?rep(107,j=>circle(1000*rand(j+33),330*rand(j+1),1+rand(j)*1.7,'spray',.91)):'';
 const foreground=path('M0 299 55 328 111 340 178 364 259 392H0ZM1000 282 920 334 799 367 711 396H1000Z','ink61')+
  forest(-7,375,8,1.78,'ink61',21)+forest(895,367,8,1.82,'ink61',18)+rep(38,j=>circle(j%2===0?rand(j)*175:1000-rand(j)*174,383-rand(j+30)*21,2+rand(j)*9,'ink61'));
 return '<svg viewBox="0 0 1000 386" role="img" aria-label="'+labels[which]+'插图">'+defs+sky+land+subject+foreground+flakes+'</svg>';
}
function render(name,e={}){
 const seasonal=['rescue','delivery','power'].includes(name);
 const text=[e.title,e.original,e.deck,e.summary].join(' ');
 const cold=snowWeather.test(text)||/过冬|冬季|防寒/.test(text);
 const palette=seasonal&&!cold?'valley':['snow','winterSport'].includes(name)||seasonal?'winter':
  name==='theater'?'show':['park','sport','landscape'].includes(name)?'park':'town';
 return '<span class="scene-art" data-scene="'+name+'" data-sky="'+palette+'">'+draw(name)+'</span>';
}
return {choose,render};
})();
if(typeof module!=='undefined')module.exports=Scenes;
