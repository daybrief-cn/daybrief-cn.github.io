'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const Brief = require('../js/briefing.js');
const notices = require('../public/data/notices.json');
const names = ['学生','企业主','车主'];
const prefs = opts => Brief.profile(opts,names);
const event = (id,title) => ({id,title,summary:'报道摘要',sources:[{url:'https://example.org/'+id,platform:'央视网'}]});
const notice = (id,date='2026-12-18') => Brief.asNotice(notices.find(n=>n.id===id), date);

test('读取旧身份，忽略未知选项、重复值和损坏的字段',()=>{
 assert.deepEqual(Brief.profile(null,names,['学生','其他']),{people:['学生'],topics:[],city:'',keyword:''});
 assert.deepEqual(prefs({topics:['体育赛事','体育赛事','民生服务','考试考证','科技数码'],people:'学生',city:42}).topics,['体育赛事','民生服务','考试考证']);
 assert.deepEqual(prefs({people:'学生'}).people,[]);
});
test('明确选择优先于职业，企业主不会自动订阅会计考试',()=>{
 const p=prefs({people:['企业主']});
 assert.equal(Brief.match(notice('accounting-2027'),p).score,0);
 assert.ok(Brief.match(event('a','企业营商环境优化'),p).score);
 assert.equal(Brief.match(event('a','企业营商环境优化'),prefs({...p,topics:['体育赛事']})).score,0);
 assert.ok(Brief.match(notice('accounting-2027'),prefs({topics:['财税报销']})).score);
 assert.equal(Brief.match(notice('rail-receipt'),prefs({topics:['交通出行']})).score,0);
});
test('城市与适用地区匹配，考试通知没有发布前不展示，过期后退出精选',()=>{
 const exam=notice('zj-grad-2027');
 assert.equal(Brief.match(exam,prefs({city:'杭州市',topics:['考试考证']})).reason,'浙江');
 assert.equal(Brief.match(exam,prefs({city:'厦门市',topics:['考试考证']})).score,0);
 assert.equal(notice('zj-grad-2027','2026-11-30'),null);
 assert.equal(notice('zj-grad-2027','2026-12-20').ended,false);
 const ended=notice('zj-grad-2027','2026-12-21');
 assert.equal(Brief.select([],[],[ended],prefs({keyword:'研考'})).picked.length,0);
});
test('输入具体考种后，优先显示该考试，地区本身不足以确认报考意愿',()=>{
 const options=[notice('zj-grad-2027'),notice('accounting-2027')];
 const p=prefs({city:'杭州市',keyword:'初级会计',topics:['考试考证']});
 assert.equal(Brief.select([],[],options,p).picked[0].id,'notice-accounting-2027');
 assert.equal(Brief.match(options[0],prefs({city:'杭州'})).score,0);
});

test('无正文梳理、无来源以及平台热榜不能进入个性化首页',()=>{
 const a=event('a','新剧开播');
 const events=[{...a,summary:''},{...a,sources:[]},{...a,sources:[{platform:'热榜',url:'https://example.org/'}]}];
 assert.equal(Brief.select([],events,[],prefs({topics:['影视综艺']})).picked.length,0);
});
test('有来源的兴趣内容进入首页，公共紧急提醒仍优先，最多十件且同一编号只出现一次',()=>{
 const top=Array.from({length:10},(_,i)=>event(String(i),i?'要闻'+i:'本地停课紧急通知'));
 const more=[event('new','春晚节目发布'),event('train','铁路新线通车')];
 const update=event('1','后续报道');
 const {picked}=Brief.select(top,[...top,...more],[],prefs({topics:['交通出行','影视综艺']}),[update]);
 assert.equal(picked[0].id,'0');
 assert.equal(picked.length,10);
 assert.equal(new Set(picked.map(e=>e.id)).size,10);
 assert.ok(more.every(e=>picked.includes(e)));
 assert.equal(top[1].title,'要闻1');
});
test('同一原文的两个级别在首页只占一条，相关页分别保留',()=>{
 const options=[notice('accounting-2027'),notice('accounting-middle-2027')];
 const {picked,related}=Brief.select([],[],options,prefs({topics:['财税报销']}));
 assert.equal(picked.length,1);assert.equal(related.length,2);
});
test('新闻对照只统计上次阅读之后有来源且未重复的进展',()=>{
 const step={date:'2026-12-17',slot:'noon',summary:'预计明天恢复',source:'https://example.org/'};
 const evening={...step,slot:'evening'};
 const e={history:[step,{...evening,update:step.summary},{...evening,source:'',update:'未经核实'},
  {...evening,update:'已经恢复'},{...evening,update:'已经恢复'}]};
 assert.deepEqual(Brief.differences(e,'2026-12-17-0').map(s=>s.update),['已经恢复']);
 assert.deepEqual(Brief.differences(e,Brief.version(e)),[]);
 assert.deepEqual(Brief.differences(e,undefined),[]);
});
test('更正后只沿用各版都保留的步骤，删除再恢复的同名步骤需要重勾',()=>{
 const e=notice('zj-grad-2027');
 assert.equal(Brief.version(e),2);
 assert.equal(Brief.differences(e,1).length,1);
 const row={version:1,tasks:['核对准考证上的考点和场次','改过的步骤']};
 assert.deepEqual(Brief.retainedTasks(e,row),[e.tasks[0]]);
 const reverted={...e,versions:[e.versions[0],{tasks:[]},e.versions[1]]};
 assert.deepEqual(Brief.retainedTasks(reverted,row),[]);
 // Reading the new edition does not re-check a step from the previous version.
 assert.deepEqual(Brief.retainedTasks(reverted,{...row,version:3,taskVersion:1}),[]);
 assert.deepEqual(Brief.retainedTasks(reverted,{...row,version:3,taskVersion:3}),[e.tasks[0]]);
});
