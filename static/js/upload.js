import { displayChat, getMessages, BASE_URL, eventStatus } from "./main.js";


const uploadForm = document.querySelector('#upload-form')
const uploadBtn = document.querySelector('#upload-btn')
const uploadedDocuments = document.querySelector('#uploaded-documents')
const dropdownButton = document.querySelector('#chat-dropdown-button')
const dropdownLabel = document.querySelector('#chat-dropdown-label')
const dropdownChevron = document.querySelector('#chat-dropdown-chevron')


// JSON format plain text inside HTML tags
const documentIdList = document.querySelector("#document-id-list");

const documents = JSON.parse(documentIdList.textContent)

function setDropdownOpen(open) {
    uploadedDocuments.classList.toggle('hidden', !open)
    dropdownButton.setAttribute('aria-expanded', String(open))
    dropdownChevron.classList.toggle('rotate-180', open)
}

dropdownButton.addEventListener('click', () => {
    setDropdownOpen(dropdownButton.getAttribute('aria-expanded') !== 'true')
})

document.addEventListener('click', event => {
    if (!event.target.closest('#chat-dropdown-button') && !event.target.closest('#uploaded-documents')) {
        setDropdownOpen(false)
    }
})

document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && dropdownButton.getAttribute('aria-expanded') === 'true') {
        setDropdownOpen(false)
        dropdownButton.focus()
    }
})


async function uploadFile(event) {
        event.preventDefault()
    try {
        uploadBtn.disabled = true
        eventStatus.classList.remove("hidden")
        eventStatus.textContent = "Uploading please wait..."

        const formData = new FormData()
        const fileInput = document.querySelector('#file-input')

        if(!fileInput.files.length){
            eventStatus.textContent = 'Please select a file to upload'
            console.error("No File uploaded")

            return
        }

        formData.append("file", fileInput.files[0])     //file matches FastAPI parameter name

        const response = await fetch(`${BASE_URL}/upload`, {
            method : "POST",
            body : formData
        })
        uploadForm.reset()
        
        const data = await response.json()
        
        if(!response.ok){
            throw new Error(data.detail || `HTTP Error ${response.status}`);
        }

        // Upload success
        eventStatus.textContent = "Upload Successful"
        setTimeout(() => {
            eventStatus.textContent = ''
            eventStatus.classList.add("hidden")
            }, 6000);

        
        documents.push({ document_id: data.document_id, filename: data.filename })

        documentsUploaded()
        
        // display uses the newly uploaded doc id and shows the messeges onscreen
        displayChat(data.document_id, data.chat)
        dropdownLabel.textContent = data.filename
        
        return data
    } catch (error) {
        eventStatus.textContent = error.message || "Oops. Something went wrong. Please try again."
        throw error
    }
    finally {
        uploadBtn.disabled = false
    }
}


uploadForm.addEventListener('submit', uploadFile)






async function documentsUploaded(){

    documentIdList.classList.add("hidden")  // hides the document id list returned from backend

    // cleared out to avoid appending on top of old data
    uploadedDocuments.replaceChildren()

    if (documents.length === 0) {
        dropdownLabel.textContent = 'No uploaded chats'
        dropdownButton.disabled = true
        dropdownButton.classList.add('cursor-not-allowed', 'opacity-60')
        return
    }
    dropdownButton.disabled = false
    dropdownButton.classList.remove('cursor-not-allowed', 'opacity-60')

    documents.forEach(({ document_id: docID, filename }) =>{
        const documentButton = document.createElement('button')
        documentButton.type = 'button'
        documentButton.setAttribute('role', 'menuitem')
        documentButton.className = 'block w-full truncate rounded-lg px-3 py-2.5 text-left text-sm text-[#34483b] transition hover:bg-[#edf8f0] hover:text-[#116d57] active:scale-[0.99] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-[#16856b]'
        documentButton.textContent = filename
        uploadedDocuments.append(documentButton)

        // each document returns the messages with that id
        documentButton.addEventListener('click', ()=>{
            dropdownLabel.textContent = filename
            setDropdownOpen(false)
            getMessages(docID).catch(error => {
                eventStatus.textContent = error.message || 'Could not load this chat.'
            })
        })


})
}

documentsUploaded()
