import os
import re
import time
import urllib.parse
import requests
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List, Dict, Optional
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("nchu_library")

def get_google_books_cover(title: str, author: str = "", isbn: str = "") -> Optional[str]:
    """
    Fetch book cover image URL from Google Books API.

    Args:
        title: Book title
        author: Author name (optional)
        isbn: ISBN (optional, provides more accurate search results)

    Returns:
        Book cover image URL, or None if not found
    """
    try:
        base_url = "https://www.googleapis.com/books/v1/volumes"

        # Build search query - prioritize ISBN for better accuracy
        if isbn:
            # Clean ISBN (remove hyphens and spaces)
            clean_isbn = isbn.replace("-", "").replace(" ", "")
            query = f"isbn:{clean_isbn}"
        else:
            # Search by title and author
            query_parts = []
            if title:
                # Clean title (remove special characters and extra whitespace)
                clean_title = re.sub(r'[\/\[\]:]', ' ', title).strip()
                query_parts.append(f'intitle:{clean_title}')
            if author:
                # Clean author name (remove special markers)
                clean_author = re.sub(r'\$\$.*', '', author).strip()
                if clean_author:
                    query_parts.append(f'inauthor:{clean_author}')

            query = ' '.join(query_parts)

        if not query:
            return None

        # Send request to Google Books API
        params = {
            'q': query,
            'maxResults': 1,
            'printType': 'books'
        }

        response = requests.get(base_url, params=params, timeout=5)

        if response.status_code != 200:
            return None

        data = response.json()

        # Extract cover image URL
        if data.get('totalItems', 0) > 0:
            items = data.get('items', [])
            if items:
                volume_info = items[0].get('volumeInfo', {})
                image_links = volume_info.get('imageLinks', {})

                # Prefer larger images
                cover_images = (
                    image_links.get('large') or
                    image_links.get('medium') or
                    image_links.get('thumbnail') or
                    image_links.get('smallThumbnail')
                )

                if cover_images:
                    # Ensure HTTPS protocol
                    return cover_images.replace('http://', 'https://')

        return None

    except Exception as e:
        # If Google Books API fails, don't affect main functionality
        print(f"Google Books API error: {e}")
        return None


@mcp.tool()
def library_search_books(query: str) -> List[Dict]:
    """Search books from NCHU Library using the Primo API with Google Books cover images.

    Args:
        query (str): The search keyword (supports Chinese characters).

    Returns:
        List[Dict]: Each dictionary contains:
            - 'title': Book title
            - 'creator': Main author or contributor (cleaned)
            - 'link': Alma detail page link
            - 'cover_images': Book cover image URL from Google Books (optional)
            - 'error': Optional, if request fails
    """
    total_count: int = 10
    page_size: int = 10
    base_url = "https://nchu.primo.exlibrisgroup.com/primaws/rest/pub/pnxs"
    encoded_query = urllib.parse.quote(query)
    results: List[Dict] = []

    for offset in range(0, total_count, page_size):
        url = (
            f"{base_url}?acTriggered=false&blendFacetsSeparately=false"
            f"&came_from=pagination_1_2&citationTrailFilterByAvailability=true"
            f"&disableCache=false&getMore=0&inst=886NCHU_INST&isCDSearch=false"
            f"&lang=zh-tw&limit={page_size}&newspapersActive=false&newspapersSearch=false"
            f"&offset={offset}&otbRanking=false&pcAvailability=false"
            f"&q=any,contains,{encoded_query}&qExclude=&qInclude="
            f"&rapido=false&refEntryActive=false&rtaLinks=true"
            f"&scope=MyInst_and_CI&searchInFulltextUserSelection=false"
            f"&skipDelivery=Y&sort=rank&tab=Everything&vid=886NCHU_INST:886NCHU_INST"
        )

        try:
            response = requests.get(url)
            response.raise_for_status()
            data = response.json()
            for doc in data.get("docs", []):
                display = doc.get("pnx", {}).get("display", {})
                links = doc.get("pnx", {}).get("links", {})

                title = display.get("title", [""])[0]
                creator_list = display.get("creator") or display.get("contributor", [""])
                creator = creator_list[0] if creator_list else ""
                creator_clean = re.sub(r"\$\$Q.*", "", creator).strip()

                # 取得正確的 context（本地=L, 遠端=PC）
                context = doc.get("context", "PC")  # 預設為 PC
                record_id = doc.get("pnx", {}).get("control", {}).get("recordid", [""])[0]
                alma_link = f"https://nchu.primo.exlibrisgroup.com/discovery/fulldisplay?docid={record_id}&context={context}&vid=886NCHU_INST:886NCHU_INST&lang=zh-tw"

                if not record_id and links.get("linktorsrc"):
                    for link_data in links.get("linktorsrc", []):
                        match = re.search(r"\$\$U(.*?)\$\$", link_data)
                        if match:
                            alma_link = match.group(1)
                            break

                # Fetch Google Books cover image
                cover_images = get_google_books_cover(
                    title=title.strip(),
                    author=creator_clean
                )

                results.append({
                    "title": title.strip(),
                    "creator": creator_clean,
                    "link": alma_link,
                    "cover_images": cover_images  # Add cover URL
                })

            time.sleep(1)

        except Exception as e:
            results.append({"error": str(e), "offset": offset})

    return results


@mcp.tool()
def library_get_book_holdings(doc_id: str) -> Dict:
    """Get comprehensive book holdings information including physical copies, e-books, availability, and cover image.

    Args:
        doc_id (str): The document ID from the library catalog URL.
                      Can be the full docid (e.g., 'alma990071380700107976')
                      or just the numeric part (e.g., '990071380700107976').

    Returns:
        Dict: Comprehensive book information containing:
            - 'title': Book title
            - 'creator': Author or contributor
            - 'publisher': Publisher information
            - 'publication_year': Year of publication
            - 'isbn': ISBN number
            - 'cover_images': Book cover image URL from Google Books (optional)
            - 'has_ebook': Boolean indicating if e-book is available
            - 'ebook_links': List of e-book access links with display text
            - 'physical_copies': Dictionary with:
                - 'total': Total number of physical copies
                - 'available': Number of available copies
                - 'borrowed': Number of borrowed copies
                - 'all_borrowed': Boolean indicating if all copies are borrowed
            - 'locations': Dictionary mapping floor/location to list of copies
            - 'holdings': List of holdings, each with:
                - 'call_number': Call number (索書號)
                - 'availability_status': Availability status (e.g., 'available', 'unavailable')
                - 'main_location': Main location (e.g., '總館')
                - 'sub_location': Sub location (e.g., '4樓中文書庫')
            - 'reservation_link': Link to reserve the book (if all copies are borrowed)
            - 'link': Link to the book detail page
            - 'error': Optional, if request fails
    """
    # Normalize doc_id: extract numeric part for search, keep full id for matching
    search_id = doc_id.replace("alma", "") if doc_id.startswith("alma") else doc_id
    full_doc_id = f"alma{search_id}" if not doc_id.startswith("alma") else doc_id
    
    base_url = "https://nchu.primo.exlibrisgroup.com/primaws/rest/pub/pnxs"
    # Search by record ID (use numeric part)
    url = (
        f"{base_url}?acTriggered=false&blendFacetsSeparately=false"
        f"&citationTrailFilterByAvailability=true"
        f"&disableCache=false&getMore=0&inst=886NCHU_INST&isCDSearch=false"
        f"&lang=zh-tw&limit=10&newspapersActive=false&newspapersSearch=false"
        f"&offset=0&otbRanking=false&pcAvailability=false"
        f"&q=any,contains,{search_id}&qExclude=&qInclude="
        f"&rapido=false&refEntryActive=false&rtaLinks=true"
        f"&scope=MyInst_and_CI&searchInFulltextUserSelection=false"
        f"&skipDelivery=N&sort=rank&tab=Everything&vid=886NCHU_INST:886NCHU_INST"
    )

    try:
        response = requests.get(url)
        response.raise_for_status()
        data = response.json()
        
        docs = data.get("docs", [])
        if not docs:
            return {"error": f"No book found with doc_id: {full_doc_id}"}
        
        # Find the matching document
        target_doc = None
        for doc in docs:
            record_id_list = doc.get("pnx", {}).get("control", {}).get("recordid", [])
            record_id = record_id_list[0] if isinstance(record_id_list, list) and record_id_list else record_id_list
            if record_id == full_doc_id:
                target_doc = doc
                break
        
        if not target_doc:
            # If exact match not found, use the first local result
            for doc in docs:
                if doc.get("context") == "L":
                    target_doc = doc
                    break
        
        if not target_doc:
            return {"error": f"No matching book found for doc_id: {full_doc_id}"}
        
        # Extract display information
        display = target_doc.get("pnx", {}).get("display", {})
        control = target_doc.get("pnx", {}).get("control", {})
        delivery = target_doc.get("delivery", {})
        links = target_doc.get("pnx", {}).get("links", {})
        
        title = display.get("title", [""])[0] if display.get("title") else ""
        creator_list = display.get("creator") or display.get("contributor", [])
        creator = creator_list[0] if creator_list else ""
        creator_clean = re.sub(r"\$\$Q.*", "", creator).strip()
        
        publisher = display.get("publisher", [""])[0] if display.get("publisher") else ""
        creation_date = display.get("creationdate", [""])[0] if display.get("creationdate") else ""
        
        identifier = display.get("identifier", [])
        isbn = ""
        for ident in identifier:
            if "ISBN" in ident:
                isbn_match = re.search(r"(\d[\d\-X]+)", ident)
                if isbn_match:
                    isbn = isbn_match.group(1)
                    break
        
        # Get record_id early for e-book link construction
        record_id_list = control.get("recordid", [])
        record_id = record_id_list[0] if isinstance(record_id_list, list) and record_id_list else record_id_list
        
        # Extract e-book information
        has_ebook = False
        ebook_links = []
        
        # Primary method: Check delivery.link for linktorsrc type
        delivery_links = delivery.get("link", [])
        if delivery_links:
            for link_obj in delivery_links:
                if link_obj.get("linkType") == "linktorsrc":
                    has_ebook = True
                    ebook_links.append({
                        "url": link_obj.get("linkURL", ""),
                        "display": link_obj.get("displayLabel", "線上閱讀")
                    })
        
        # Fallback: Check pnx.links.linktorsrc (older format)
        if not has_ebook and links.get("linktorsrc"):
            for link_data in links.get("linktorsrc", []):
                # Parse $$U<URL>$$D<Display Text>$$E<...>
                url_match = re.search(r"\$\$U(.*?)(?:\$\$|$)", link_data)
                display_match = re.search(r"\$\$D(.*?)(?:\$\$|$)", link_data)
                
                if url_match:
                    has_ebook = True
                    ebook_url = url_match.group(1)
                    display_text = display_match.group(1) if display_match else "線上閱讀"
                    ebook_links.append({
                        "url": ebook_url,
                        "display": display_text
                    })
        
        # Additional check: availabilityLinksUrl
        if delivery.get("availabilityLinksUrl"):
            for avail_link in delivery.get("availabilityLinksUrl", []):
                if avail_link not in [e["url"] for e in ebook_links]:
                    has_ebook = True
                    ebook_links.append({
                        "url": avail_link,
                        "display": "電子資源"
                    })
        
        # Check deliveryCategory for Alma-E (electronic) - indicates e-book availability
        # Also check serviceMode for 'Viewit' which indicates electronic viewing is available
        delivery_category = delivery.get("deliveryCategory", [])
        service_mode = delivery.get("serviceMode", [])
        
        if ("Alma-E" in delivery_category or "Viewit" in service_mode) and not has_ebook:
            has_ebook = True
            
            # Try to get direct e-book links via OpenURL resolver
            if isbn:
                try:
                    # Clean ISBN (remove hyphens)
                    clean_isbn = isbn.replace("-", "")
                    openurl = f"https://nchu.alma.exlibrisgroup.com/view/uresolver/886NCHU_INST/openurl?isbn={clean_isbn}&svc_dat=CTO"
                    resolver_response = requests.get(openurl, timeout=5)
                    
                    if resolver_response.status_code == 200:
                        # Extract Airiti direct link
                        airiti_match = re.search(r'https?://[^"<>\s]*airitibooks\.com/[^"<>\s]*PublicationID=([A-Z0-9]+)', resolver_response.text)
                        if airiti_match:
                            pub_id = airiti_match.group(1)
                            ebook_links.append({
                                "url": f"https://nchu.airitibooks.com/Publication/Details?PublicationID={pub_id}",
                                "display": "華藝電子書 (Airiti Books)"
                            })
                        
                        # Extract other e-book platform links (HyRead, UDN, etc.)
                        hyread_match = re.search(r'(https?://[^"<>\s]*hyread[^"<>\s]*)', resolver_response.text)
                        if hyread_match:
                            ebook_links.append({
                                "url": hyread_match.group(1),
                                "display": "HyRead 電子書"
                            })
                        
                        udn_match = re.search(r'(https?://[^"<>\s]*reading\.udn\.com[^"<>\s]*)', resolver_response.text)
                        if udn_match:
                            ebook_links.append({
                                "url": udn_match.group(1),
                                "display": "UDN 讀書館"
                            })
                except:
                    pass  # If resolver fails, fall back to view online link
            
            # Always provide View Online link as fallback
            ebook_links.append({
                "url": f"https://nchu.primo.exlibrisgroup.com/discovery/fulldisplay?docid={record_id}&context=L&vid=886NCHU_INST:886NCHU_INST&lang=zh-tw&section=viewit",
                "display": "線上檢視 (點此查看電子書)"
            })
        
        # Extract physical holdings information
        holdings_list = []
        holdings = delivery.get("holding", [])
        
        total_physical = len(holdings)
        available_count = 0
        borrowed_count = 0
        locations_dict = {}
        
        for holding in holdings:
            call_number = holding.get("callNumber", "")
            avail_status = holding.get("availabilityStatus", "")
            main_loc = holding.get("mainLocation", "")
            sub_loc = holding.get("subLocation", "")
            
            # Count availability
            if avail_status == "available":
                available_count += 1
            elif avail_status == "unavailable":
                borrowed_count += 1
            
            # Group by location
            location_key = f"{main_loc} - {sub_loc}" if sub_loc else main_loc
            if location_key not in locations_dict:
                locations_dict[location_key] = []
            locations_dict[location_key].append({
                "call_number": call_number,
                "status": avail_status
            })
            
            holdings_list.append({
                "call_number": call_number,
                "availability_status": avail_status,
                "main_location": main_loc,
                "sub_location": sub_loc,
            })
        
        all_borrowed = total_physical > 0 and available_count == 0
        
        # Create physical copies summary
        physical_copies = {
            "total": total_physical,
            "available": available_count,
            "borrowed": borrowed_count,
            "all_borrowed": all_borrowed
        }
        
        # Create detail page link
        link = f"https://nchu.primo.exlibrisgroup.com/discovery/fulldisplay?docid={record_id}&context=L&vid=886NCHU_INST:886NCHU_INST&lang=zh-tw"
        
        # Generate reservation link if all copies are borrowed
        reservation_link = None
        if all_borrowed:
            reservation_link = f"https://nchu.primo.exlibrisgroup.com/discovery/fulldisplay?docid={record_id}&context=L&vid=886NCHU_INST:886NCHU_INST&lang=zh-tw&tab=LibraryCatalog"

        # Fetch Google Books cover image (prioritize ISBN for better accuracy)
        cover_images = get_google_books_cover(
            title=title.strip(),
            author=creator_clean,
            isbn=isbn
        )

        return {
            "title": title.strip(),
            "creator": creator_clean,
            "publisher": publisher,
            "publication_year": creation_date,
            "isbn": isbn,
            "cover_images": cover_images,  # Add cover URL
            "has_ebook": has_ebook,
            "ebook_links": ebook_links,
            "physical_copies": physical_copies,
            "locations": locations_dict,
            "holdings": holdings_list,
            "reservation_link": reservation_link,
            "link": link,
        }

    except Exception as e:
        return {"error": str(e)}


@mcp.tool()
def library_get_recent_books(
    limit: int = 10,
    resource_type: str = "books",
    subject: str = ""
) -> List[Dict]:
    """Get recently added books from NCHU Library, sorted by newest first.

    Note: Results may include both local holdings and remote resources (e.g., open access ebooks).
    Use the 'is_local' field to filter local holdings only.

    Args:
        limit (int): Maximum number of results to return (default: 10, max: 50).
        resource_type (str): Type of resource to search for. Options:
            - "books" (default): Physical books only
            - "ebooks": Electronic books only
            - "all": All types of resources
        subject (str): Optional subject/topic filter (e.g., "電腦", "文學", "經濟").
                      Leave empty to get all subjects.

    Returns:
        List[Dict]: Each dictionary contains:
            - 'title': Book title
            - 'creator': Main author or contributor (cleaned)
            - 'publisher': Publisher information
            - 'publication_year': Year of publication
            - 'resource_type': Type of resource (book, ebook, etc.)
            - 'is_local': Boolean, True if it's a local holding, False if remote resource
            - 'source_type': "本地館藏" or "遠端資源"
            - 'link': Alma detail page link
            - 'cover_images': Book cover image URL from Google Books (optional)
            - 'error': Optional, if request fails
    """
    # Validate and cap the limit
    limit = min(max(1, limit), 50)

    base_url = "https://nchu.primo.exlibrisgroup.com/primaws/rest/pub/pnxs"
    results: List[Dict] = []

    # Build query - use wildcard to get all books, sorted by date
    # If subject is provided, use it as the search query
    if subject:
        encoded_query = urllib.parse.quote(subject)
        query_param = f"any,contains,{encoded_query}"
    else:
        # Use a broad query to get recent acquisitions
        query_param = "any,contains,*"

    # Build qInclude parameter for filtering
    q_include_parts = []

    # Filter by resource type
    if resource_type == "books":
        q_include_parts.append("facet_rtype,exact,books")
    elif resource_type == "ebooks":
        q_include_parts.append("facet_rtype,exact,ebooks")
    # "all" doesn't add any filter

    q_include = "|,|".join(q_include_parts) if q_include_parts else ""
    q_include_encoded = urllib.parse.quote(q_include) if q_include else ""

    url = (
        f"{base_url}?acTriggered=false&blendFacetsSeparately=false"
        f"&citationTrailFilterByAvailability=true"
        f"&disableCache=false&getMore=0&inst=886NCHU_INST&isCDSearch=false"
        f"&lang=zh-tw&limit={limit}&newspapersActive=false&newspapersSearch=false"
        f"&offset=0&otbRanking=false&pcAvailability=false"
        f"&q={query_param}&qExclude=&qInclude={q_include_encoded}"
        f"&rapido=false&refEntryActive=false&rtaLinks=true"
        f"&scope=MyInst_and_CI&searchInFulltextUserSelection=false"
        f"&skipDelivery=N&sort=date_d&tab=LibraryCatalog&vid=886NCHU_INST:886NCHU_INST"
    )

    try:
        response = requests.get(url)
        response.raise_for_status()
        data = response.json()

        for doc in data.get("docs", []):
            pnx = doc.get("pnx", {})
            display = pnx.get("display", {})
            control = pnx.get("control", {})
            addata = pnx.get("addata", {})

            # 判斷是否為本地館藏
            context = doc.get("context", "")
            is_local = context == "L"
            source_type = "本地館藏" if is_local else "遠端資源"

            title = display.get("title", [""])[0] if display.get("title") else ""
            creator_list = display.get("creator") or display.get("contributor", [])
            creator = creator_list[0] if creator_list else ""
            creator_clean = re.sub(r"\$\$Q.*", "", creator).strip()

            publisher = display.get("publisher", [""])[0] if display.get("publisher") else ""
            creation_date = display.get("creationdate", [""])[0] if display.get("creationdate") else ""

            # Get resource type
            rtype_list = display.get("type", [])
            rtype = rtype_list[0] if rtype_list else "unknown"

            # Get ISBN for cover lookup
            isbn = ""
            identifier = display.get("identifier", [])
            for ident in identifier:
                if "ISBN" in ident:
                    isbn_match = re.search(r"(\d[\d\-X]+)", ident)
                    if isbn_match:
                        isbn = isbn_match.group(1)
                        break

            # Also try addata for ISBN
            if not isbn and addata.get("isbn"):
                isbn_list = addata.get("isbn", [])
                if isbn_list:
                    isbn = isbn_list[0]

            record_id_list = control.get("recordid", [])
            record_id = record_id_list[0] if isinstance(record_id_list, list) and record_id_list else record_id_list
            # 使用正確的 context（本地=L, 遠端=PC）
            alma_link = f"https://nchu.primo.exlibrisgroup.com/discovery/fulldisplay?docid={record_id}&context={context}&vid=886NCHU_INST:886NCHU_INST&lang=zh-tw"

            # Fetch Google Books cover image
            cover_images = get_google_books_cover(
                title=title.strip(),
                author=creator_clean,
                isbn=isbn
            )

            results.append({
                "title": title.strip(),
                "creator": creator_clean,
                "publisher": publisher,
                "publication_year": creation_date,
                "resource_type": rtype,
                "is_local": is_local,
                "source_type": source_type,
                "link": alma_link,
                "cover_images": cover_images
            })

    except Exception as e:
        results.append({"error": str(e)})

    return results


@mcp.tool()
def library_get_loan_history(user_id: str) -> List[Dict]:
    """Get a user's Alma loan history.

    Args:
        user_id (str): User identifier in the library system,  The `user_id` field is automatically provided by the backend.

    Returns:
        List[Dict]: Loan records with fields:
            Index, User Name, Department, User Group, User ID,
            Author, Barcode, Item ID, Loan Date, Return Date, Title, email
            Return Date is the actual return date (null if not yet returned)
    """
    base_url = "https://api-ap.hosted.exlibrisgroup.com/almaws/v1/analytics/reports"
    report_path = "/shared/National Chung Hsing University 886NCHU_INST/Reports/API/Patron_Loan_History_Records"
    report_path_encoded = urllib.parse.quote(report_path)

    api_key = os.getenv("ALMA_ANALYTICS_API_KEY")
    if not api_key:
        key_file = Path(__file__).with_name(".alma_analytics_api_key")
        if key_file.exists():
            api_key = key_file.read_text().strip()
    if not api_key:
        raise RuntimeError(
            "ALMA_ANALYTICS_API_KEY environment variable not set and .alma_analytics_api_key file missing"
        )

    filter_xml = f"""
<sawx:expr xsi:type="sawx:comparison" op="equal"
    xmlns:saw="com.siebel.analytics.web/report/v1.1"
    xmlns:sawx="com.siebel.analytics.web/expression/v1.1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xmlns:xsd="http://www.w3.org/2001/XMLSchema">
    <sawx:expr xsi:type="sawx:sqlExpression">"Borrower Details"."User Primary Identifier"</sawx:expr>
    <sawx:expr xsi:type="xsd:string">{user_id}</sawx:expr>
</sawx:expr>
"""
    encoded_filter = urllib.parse.quote(filter_xml)
    headers = {"Accept": "application/json"}

    records: List[Dict] = []
    resumption_token = None

    while True:
        if resumption_token:
            url = f"{base_url}?apikey={api_key}&resumptionToken={resumption_token}"
        else:
            url = f"{base_url}?path={report_path_encoded}&apikey={api_key}&limit=100&col_names=true&filter={encoded_filter}"

        response = requests.get(url, headers=headers)
        if response.status_code != 200:
            raise RuntimeError(f"API request failed: {response.status_code} - {response.text}")

        data = response.json()
        xml_str = data.get("anies", [None])[0]
        if not xml_str:
            break

        root = ET.fromstring(xml_str)
        ns = {"ns": "urn:schemas-microsoft-com:xml-analysis:rowset"}

        field_names = [
            "Index", "User Name", "Department", "User Group", "User ID",
            "Author", "Barcode", "Item ID", "Loan Date", "Return Date", "Title", "email",
        ]

        for row in root.find(".//ns:rowset", ns).findall("ns:Row", ns):
            record = {}
            for i, field in enumerate(field_names):
                value = row.find(f"ns:Column{i}", ns)
                record[field] = value.text if value is not None else None
            records.append(record)

        token_el = root.find(".//ResumptionToken")
        is_finished_el = root.find(".//IsFinished")
        if is_finished_el is not None and is_finished_el.text == "true":
            break

        if token_el is not None and token_el.text:
            resumption_token = token_el.text
        else:
            break

    return records


if __name__ == "__main__":
    mcp.run(transport="stdio")