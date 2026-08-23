import re
from urllib import response
from ollama import chat

from ollama import ChatResponse

# Define the user message with the task description and traceroute data
user_message = '''
Can you take this traceroute data and extract only the IP addresses, excluding the text and domain names:

TTracing route to www.internationalnews.com [13.248.169.48] over a maximum of 30 hops:
...   1    15 ms    19 ms    19 ms  172.20.10.1
...   2     *        *        *     Request timed out.
...   3    90 ms    57 ms    38 ms  10.202.61.13
...   4    77 ms    56 ms    56 ms  10.202.63.2
...   5    55 ms    28 ms    50 ms  10.202.63.5
...   6    35 ms    61 ms    33 ms  156.38.63.192
...   7    77 ms    47 ms    53 ms  197.215.130.132
...   8    88 ms    48 ms    61 ms  62.75.3.173
...   9   123 ms   157 ms   154 ms  62.75.4.126
...  10   171 ms   153 ms   159 ms  62.75.27.146
...  11     *        *        *     Request timed out.
...  12     *        *        *     Request timed out.
...  13     *        *        *     Request timed out.
...  14     *        *        *     Request timed out.
...  15     *        *        *     Request timed out.
...  16     *        *        *     Request timed out.
...  17   163 ms   152 ms   158 ms  13.248.169.48

Trace complete.

Please provide the output with only the IP addresses, one per line.
'''

# Start the chat interaction
response = ChatResponse = chat(model='deepseek-r1', messages=[{'role': 'user', 'content': user_message}],
)

# Process the streamed response and print only the IP addresses
print(response['message']['content'])
# or access fields directly from the response object
print(response.message.content)