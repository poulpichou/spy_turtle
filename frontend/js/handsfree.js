(() => {
    const button=document.getElementById('message-ask'),message=document.getElementById('message'),status=document.getElementById('message-status');
    if(!button)return;
    let active=false,working=false;
    async function request(path,body){
        const response=await fetch(path,{method:body?'POST':'GET',headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});
        const data=await response.json();if(!response.ok)throw Error(data.detail||`HTTP ${response.status}`);return data;
    }
    function render(data){
        active=!!data.active;button.classList.toggle('active',active);button.setAttribute('aria-pressed',String(active));
        button.title=active?'Stop hands-free chatbot':'Ask typed question; empty message toggles hands-free chatbot';
        if(active||data.error)status.textContent=data.error||`Chatbot: ${data.phase}${data.question?' — '+data.question:''}`;
        else if(status.textContent.startsWith('Chatbot:'))status.textContent='Chatbot stopped';
    }
    async function toggle(){
        if(working)return;working=true;
        try{
            if(active)render(await request('/conversation/handsfree/stop',{}));
            else{
                const lang=document.querySelector('#speech-language-options button.selected')?.dataset.value||'fr';
                render(await request('/conversation/handsfree/start',{language:lang}));
            }
        }catch(error){status.textContent=error.message}
        finally{working=false}
    }
    // Preserve existing text-chat behavior; empty input activates hands-free.
    button.addEventListener('click',event=>{
        if(message?.value.trim()&&!active)return;
        event.stopImmediatePropagation();event.preventDefault();toggle();
    },true);
    setInterval(async()=>{
        try{const data=await request('/conversation/handsfree/status');if(active||data.active||data.error)render(data)}catch(error){}
    },1500);
})();
