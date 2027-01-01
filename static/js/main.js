import {
    Virtualizer,
    elementScroll,
    measureElement,
    observeElementOffset,
    observeElementRect,
} from './vendor/virtual-core/index.js'

export const BASE_URL = window.location.origin
const eventStatus = document.querySelector('#status')
const messageCount = document.querySelector('#chat-profile')

const statusColors = {
    success: 'text-[#157740]',
    error: 'text-[#c0362c]',
    warning: 'text-[#c7be18]',   // in progress, or something the user needs to do
}
let statusTimer = null

// Shows a message under the upload form. Pass hideAfter (in ms) to clear it automatically
export function showStatus(type, message, hideAfter) {
    clearTimeout(statusTimer)
    eventStatus.classList.remove('hidden', ...Object.values(statusColors))
    eventStatus.classList.add(statusColors[type])
    eventStatus.textContent = message
    if (hideAfter) statusTimer = setTimeout(hideStatus, hideAfter)
}

export function hideStatus() {
    clearTimeout(statusTimer)
    eventStatus.textContent = ''
    eventStatus.classList.add('hidden')
}

export let messageText
export let messageId
export const chatMessages = document.querySelector('#chat-messages')

let activeDocumentId = null
let activeVirtualizer = null
let virtualizerCleanup = null
let loadRequest = 0
let activeMessages = []
let virtualContent = null
let renderedRows = new Map()
let highlightedIds = new Set()

export function getActiveDocumentId() {
    return activeDocumentId
}

function createMessageRow(message, previousMessage) {
    const row = document.createElement('div')
    const isOwnMessage = message.sender === 'You'   // when you are the sender. though some export formats may use your unername rather than 'You'
    row.className = `flex w-full flex-col gap-3 ${isOwnMessage ? 'items-end' : 'items-start'}`

    if (message.message_date && message.message_date !== previousMessage?.message_date) {
        const dateDivider = document.createElement('div')
        dateDivider.className = 'mb-1 flex w-full justify-center'
        const dateLabel = document.createElement('span')
        dateLabel.className = 'rounded-full bg-white/90 px-3 py-1 text-[11px] font-medium text-[#68766e] shadow-sm'
        dateLabel.textContent = message.message_date
        dateDivider.append(dateLabel)
        row.append(dateDivider)
    }

    const bubble = document.createElement('article')
    bubble.dataset.messageId = String(message.message_id)
    bubble.className = `max-w-[88%] rounded-2xl px-3.5 py-2 shadow-sm sm:max-w-[75%] ${isOwnMessage ? 'rounded-br-md bg-[#d9fdd3]' : 'rounded-bl-md bg-white'}`
    if (highlightedIds.has(String(message.message_id))) bubble.classList.add('ring-2', 'ring-[#e89b2c]', 'bg-[#fff4d8]')

    if (!isOwnMessage && message.sender) {
        const sender = document.createElement('p')
        sender.className = 'mb-1 text-xs font-semibold text-[#16856b]'
        sender.textContent = message.sender
        bubble.append(sender)
    }

    messageText = document.createElement('p')
    messageText.className = 'whitespace-pre-wrap break-words text-sm leading-5 text-[#26332b]'
    messageText.dataset.chatText = ''
    messageText.textContent = message.message ?? ''

    const time = document.createElement('p')
    time.className = 'mt-1 text-right text-[10px] text-[#718078]'
    time.textContent = message.message_time ? message.message_time.replace(/:\d{2}(?=\s)/, '') : ''
    bubble.append(messageText, time)
    row.append(bubble)
    return row
}

export function displayChat(documentId, messages) {
    activeDocumentId = documentId
    loadMessages(messages)
}

export async function loadMessages(messages) {
    const request = ++loadRequest
    virtualizerCleanup?.()
    virtualizerCleanup = null
    activeVirtualizer = null
    renderedRows.clear()
    chatMessages.replaceChildren()

    const count = Array.isArray(messages) ? messages.length : 0
    messageCount.textContent = `${count.toLocaleString()} ${count === 1 ? 'message' : 'messages'}`

    if (!Array.isArray(messages) || messages.length === 0) {
        const empty = document.createElement('p')
        empty.className = 'm-auto max-w-xs text-center text-sm leading-6 text-[#78867d]'
        empty.textContent = 'No messages found in this chat.'
        chatMessages.append(empty)
        return
    }

    activeMessages = messages
    virtualContent = document.createElement('div')
    virtualContent.className = 'relative w-full flex-none'
    chatMessages.append(virtualContent)

    activeVirtualizer = new Virtualizer({
        count: messages.length,
        getScrollElement: () => chatMessages,
        estimateSize: () => 88,
        getItemKey: index => messages[index].message_id,
        overscan: 8,
        paddingStart: 16,
        paddingEnd: 16,
        scrollToFn: elementScroll,
        observeElementRect,
        observeElementOffset,
        measureElement,
        onChange: instance => renderVirtualRange(instance),
    })
    virtualizerCleanup = activeVirtualizer._didMount()
    activeVirtualizer._willUpdate()
    renderVirtualRange(activeVirtualizer)

    requestAnimationFrame(() => {
        if (request === loadRequest && activeVirtualizer) {
            activeVirtualizer.scrollToIndex(messages.length - 1, { align: 'end' })
        }
    })
}

function renderVirtualRange(virtualizer) {
    if (virtualizer !== activeVirtualizer || !virtualContent) return
    const virtualItems = virtualizer.getVirtualItems()
    virtualContent.style.height = `${virtualizer.getTotalSize()}px`
    const visibleIndexes = new Set(virtualItems.map(item => item.index))

    for (const [index, row] of renderedRows) {
        if (!visibleIndexes.has(index)) {
            row.remove()
            renderedRows.delete(index)
        }
    }
    virtualizer.measureElement(null)

    for (const virtualItem of virtualItems) {
        const index = virtualItem.index
        let row = renderedRows.get(index)
        if (!row) {
            row = createMessageRow(activeMessages[index], index ? activeMessages[index - 1] : null)
            row.dataset.index = String(index)
            row.style.position = 'absolute'
            row.style.top = '0'
            row.style.left = '0'
            row.style.width = '100%'
            row.style.paddingBottom = '12px'
            row.style.boxSizing = 'border-box'
            virtualContent.append(row)
            renderedRows.set(index, row)
            virtualizer.measureElement(row)
        }
        row.style.transform = `translateY(${virtualItem.start}px)`
    }
}

export function getChatMessages() {
    return chatMessages
}

export async function getMessages(docId) {
    chatMessages.replaceChildren()
    const loading = document.createElement('div')
    loading.className = 'm-auto flex items-center gap-3 text-sm text-[#68766e]'
    loading.innerHTML = `
        <div class="h-5 w-5 animate-spin rounded-full border-2 border-[#cbd9cf] border-t-[#157740]"></div>
        Loading messages...
    `
    chatMessages.append(loading)

    const request = ++loadRequest
    activeDocumentId = docId
    try {
        const response = await fetch(`${BASE_URL}/document/${docId}/messages`)
        const data = await response.json()
        if (!response.ok) throw new Error(data.detail || `HTTP Error ${response.status}`)
        if (request !== loadRequest) return data
        await loadMessages(data)
        return data
    } catch (error) {
        loading.remove()
        if (request === loadRequest) throw error
    }
}

export function jumpToResult(ids) {
    highlightedIds = new Set(ids.map(String))
    const index = activeMessages.findIndex(message => highlightedIds.has(String(message.message_id)))
    if (index < 0 || !activeVirtualizer) return false
    activeVirtualizer.scrollToIndex(index, { align: 'center' })
    requestAnimationFrame(() => renderVirtualRange(activeVirtualizer))
    return true
}
