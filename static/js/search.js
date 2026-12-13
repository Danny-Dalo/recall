import { BASE_URL, eventStatus, chatMessages } from "./main.js"

const searchForm = document.querySelector("#search-form")
const searchInput = document.querySelector("#search-input")

// searchForm.addEventListener("sumbit", ()=>{
//     searchResults()
// })


async function searchResults(docID, query){
    try {
            const response = await fetch (`${BASE_URL}/search`, {
                method : "POST",
                headers : {"Content-Type" : "application/json"},
                body : JSON.stringify({
                    document_id : docID,
                    query : query
                })
            })

            const results = await response.json()
            console.log(results);
            

            
            if(!response.ok){
                throw new Error(results.detail || `HTTP Error ${response.status}`)
            }

            

        }

     catch (error) {

        eventStatus.textContent = `Error: ${error.message}`
        throw error
    }
   
}


// searchResults(373, "Vee")







async function goToMessage(text) {
    // by the time this is called, chatMesseges will no longer be empty
    const targetMessage = chatMessages.querySelectorAll('#chat-text');
            targetMessage.forEach(message => {
            
            if(message.textContent.includes(text)){
                message.scrollIntoView({
                    behavior : "instant",
                    block : "start"
                })
            }
            
        })
}