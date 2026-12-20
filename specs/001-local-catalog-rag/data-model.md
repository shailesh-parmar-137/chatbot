# Data model

A product has an active staging slug, display name, optional decimal starting price in INR, pack label and plain description. The slug identifies one record per project. Never retain raw customer, order, admin or media fields.

A snapshot has a local directory ID, UTC import time, project, embedding identity and record count. Vectors correspond to normalized products. Write new snapshot → validate → publish current pointer. Chat only reads active records. Keep prior directories for recovery.

Chat requests are transient. Evidence includes a product name and slug. The server owns both the active project and data source.
