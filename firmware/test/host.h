#include <winsock2.h>
#define lwip_recv(s,p,n,f) recv(s,(char*)(p),n,f)
#define lwip_send(s,p,n,f) send(s,p,(int)(n),f)
bool random_word(uint32_t *r); uint32_t now_ms(void);
#define lwip_socket socket
#define lwip_bind(s,a,n) bind(s,a,n)
#define lwip_listen listen
#define lwip_accept(s,a,n) (int)accept(s,a,n)
#define lwip_close closesocket
#define lwip_select select
#define lwip_htons htons
void wifi_restart(void);
