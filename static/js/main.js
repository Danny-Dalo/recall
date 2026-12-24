export const BASE_URL = window.location.origin  // points to URL

export const eventStatus = document.querySelector("#status")
eventStatus.classList.add("hidden")




export let messageText
export let messageId
export let chatMessages = document.querySelector('#chat-messages')
// current document id the search function is concerned with
let activeDocumentId = null

export function getActiveDocumentId() {
    return activeDocumentId
}

// responsible for passing messeges in to get loaded and shows on the screen
export function displayChat(documentId, messages) {
    activeDocumentId = documentId
    document.dispatchEvent(new CustomEvent('chat:changed'))
    loadMessages(messages)
}





export async function loadMessages(messages) {
    chatMessages.replaceChildren()

    if (!Array.isArray(messages) || messages.length === 0) {
        const emptyMessage = document.createElement('p')
        emptyMessage.className = 'm-auto max-w-xs text-center text-sm leading-6 text-[#78867d]'
        emptyMessage.textContent = 'No messages found in this chat.'
        chatMessages.append(emptyMessage)
        return
    }

    const fragment = document.createDocumentFragment()
    let currentDate = null

    messages.forEach(message => {
        messageId = message.message_id
        const chatProfile = document.querySelector('#chat-profile')
        chatProfile.textContent = message.sender


        if (message.message_date && message.message_date !== currentDate) {
            currentDate = message.message_date
            const dateDivider = document.createElement('div')
            dateDivider.className = 'sticky top-0 z-10 self-center rounded-full bg-white/90 px-3 py-1 text-[11px] font-medium text-[#68766e] shadow-sm'
            dateDivider.textContent = message.message_date
            fragment.append(dateDivider)
        }

        const isOwnMessage = message.sender === 'You'
        const messageRow = document.createElement('div')
        messageRow.className = `flex w-full ${isOwnMessage ? 'justify-end' : 'justify-start'}`

        const bubble = document.createElement('article')
        bubble.dataset.messageId = String(message.message_id)
        bubble.className = `max-w-[88%] rounded-2xl px-3.5 py-2 shadow-sm sm:max-w-[75%] ${isOwnMessage ? 'rounded-br-md bg-[#d9fdd3]' : 'rounded-bl-md bg-white'}`

        if (!isOwnMessage && message.sender) {
            const sender = document.createElement('p')
            sender.className = 'mb-1 text-xs font-semibold text-[#16856b]'
            sender.textContent = message.sender
            bubble.append(sender)
        }

        messageText = document.createElement('p')
        messageText.className = 'whitespace-pre-wrap break-words text-sm leading-5 text-[#26332b]'
        messageText.id = 'chat-text'
        messageText.textContent = message.message ?? ''

        const messageTime = document.createElement('p')
        messageTime.className = 'mt-1 text-right text-[10px] text-[#718078]'
        messageTime.textContent = message.message_time ? message.message_time.replace(/:\d{2}(?=\s)/, '') : ''

        bubble.append(messageText, messageTime)
        messageRow.append(bubble)
        fragment.append(messageRow)

        
        if (!messageText.textContent.trim() || messageText.textContent.length === 0) {
            messageRow.classList.add("hidden")            
        }
        
        
       

        
    })
    

    chatMessages.append(fragment)
    chatMessages.scrollTop = chatMessages.scrollHeight
}




// this gives the current chat messeges that are in display, depending on when the function is called it may be empty
// its value depends on the current HTML shown on page and changes with it
export function getChatMessages(){
    return document.querySelector("#chat-messages")
}
// getChatMessages()

chatMessages = document.querySelector("#chat-messages")








// gets all messages by session and document ID and displays it in the document fragment
// This function is called when any of the document IDs onscreen are clicked
export async function getMessages(docId){
    try {
        const response = await fetch (`${BASE_URL}/document/${docId}/messages`)
        
        const data = await response.json()

        if(!response.ok){
            throw new Error(data.detail || `HTTP Error ${response.status}`)
        }

        // console.log(data)
        displayChat(docId, data)
        return data

    } catch (error) {
        console.error();
        throw error
    }

    
}





