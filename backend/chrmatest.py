import chromadb

client = chromadb.HttpClient(host="127.0.0.1", port=8001)

print(client.heartbeat())
print(client.list_collections())
